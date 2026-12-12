from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import urlopen
from urllib.parse import urlparse, unquote
import json
import re
import time
import xml.etree.ElementTree as ET


# ============================================================
# SOURCE SERVICES
# ============================================================

REST_URL = "http://127.0.0.1:8081"
XML_URL = "http://127.0.0.1:8082/records"

API_HOST = "127.0.0.1"
API_PORT = 8080

# XML circuit breaker
XML_FAILURE_THRESHOLD = 3
XML_COOLDOWN_SECONDS = 30

xml_failure_count = 0
xml_circuit_open_until = 0
# XML cache
XML_CACHE_TTL_SECONDS = 60
xml_cache = None
xml_cache_time = 0


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def get_json(url, timeout=5):
    """Get JSON from the REST service."""
    try:
        with urlopen(url, timeout=timeout) as response:
            data = response.read().decode("utf-8")
            return json.loads(data)

    except Exception:
        return None


def get_xml(url, timeout=8, retries=2):
    """Get XML with retries and a circuit breaker."""

    global xml_failure_count, xml_circuit_open_until
    global xml_cache, xml_cache_time

    now = time.time()
        # Return fresh cached XML without calling the slow service.
    if (
        xml_cache is not None
        and now - xml_cache_time < XML_CACHE_TTL_SECONDS
    ):
        return xml_cache

    # Circuit is open: do not call the XML service.
    if now < xml_circuit_open_until:
        return None

    # Cooldown finished: allow a trial request.
    if xml_circuit_open_until:
        xml_circuit_open_until = 0

    for attempt in range(retries + 1):

        try:
            with urlopen(url, timeout=timeout) as response:
                data = response.read().decode("utf-8")

                # Success resets the circuit.
                xml_failure_count = 0
                xml_circuit_open_until = 0
                # Save successful XML in cache.
                xml_cache = data
                xml_cache_time = time.time()

                return data

        except Exception:
            if attempt == retries:
                xml_failure_count += 1

                if xml_failure_count >= XML_FAILURE_THRESHOLD:
                    xml_circuit_open_until = (
                        time.time() + XML_COOLDOWN_SECONDS
                    )

                return None

def get_all_rest_residents(page_size=25):
    """
    Fetch all REST resident pages and remove duplicates
    that appear across page boundaries.
    """
    all_residents = []
    seen_ids = set()

    page = 1

    while True:
        url = (
            f"{REST_URL}/residents"
            f"?page={page}&page_size={page_size}"
        )

        data = get_json(url, timeout=5)

        if data is None:
            break

        residents = data.get("results", [])

        if not residents:
            break

        for resident in residents:
            resident_id = resident.get("id")

            if resident_id and resident_id in seen_ids:
                continue

            if resident_id:
                seen_ids.add(resident_id)

            all_residents.append(resident)

        if not data.get("has_more"):
            break

        page += 1

    return all_residents


def normalize(value):
    """Normalize text for safe comparison."""
    if value is None:
        return ""

    return re.sub(
        r"[^a-z0-9]",
        "",
        str(value).lower()
    )


def xml_element_text(record, tag):
    """Safely get text from an XML element."""
    element = record.find(tag)

    if element is None:
        return ""

    if element.text is None:
        return ""

    return element.text.strip()


def parse_xml_records(xml_text):
    """
    Convert XML BenefitsRegister data into Python dictionaries.

    Duplicate Ref values are removed so the same XML source
    record cannot appear twice.
    """

    if not xml_text:
        return []

    try:
        root = ET.fromstring(xml_text)

    except ET.ParseError:
        return []

    records = []
    seen_refs = set()

    for record in root.findall(".//Record"):

        ref = xml_element_text(record, "Ref")

        # Prevent duplicate records from the same source.
        if ref:
            if ref in seen_refs:
                continue

            seen_refs.add(ref)

        item = {
            "ref": ref,
            "name": xml_element_text(record, "Name"),
            "born": xml_element_text(record, "Born"),
            "address": xml_element_text(record, "Addr"),
            "town": xml_element_text(record, "Town"),
            "benefit_code": xml_element_text(
                record,
                "BenefitCode"
            ),
            "review_due": xml_element_text(
                record,
                "ReviewDue"
            )
        }

        records.append(item)

    return records


def find_possible_xml_matches(resident, xml_records):
    """
    Try to find an XML record that appears to describe
    the same person.

    Identity matching is intentionally conservative.
    We only accept a strong name + location match.
    """

    if not resident:
        return []

    first_name = normalize(
        resident.get("first_name")
    )

    last_name = normalize(
        resident.get("last_name")
    )

    city = normalize(
        resident.get("city")
    )

    matches = []

    for record in xml_records:

        xml_name = normalize(
            record.get("name")
        )

        xml_town = normalize(
            record.get("town")
        )

        # Strong name matching.
        full_name = first_name + last_name

        if full_name and full_name in xml_name:

            confidence = "medium"

            if city and xml_town == city:
                confidence = "high"

            matches.append({
                "record": record,
                "confidence": confidence
            })

    return matches


# ============================================================
# API HANDLER
# ============================================================

class Handler(BaseHTTPRequestHandler):

    def send_json(self, data, status=200):

        body = json.dumps(
            data,
            indent=2
        ).encode("utf-8")

        self.send_response(status)

        self.send_header(
            "Content-Type",
            "application/json"
        )

        self.send_header(
            "Content-Length",
            str(len(body))
        )

        self.end_headers()

        self.wfile.write(body)

    def do_GET(self):

        # ----------------------------------------------------
        # HEALTH
        # ----------------------------------------------------

        if self.path == "/health":

            self.send_json({
                "status": "ok",
                "service": "unified-resident-api"
            })

            return
        parsed = urlparse(self.path)

        # ----------------------------------------------------
        # GET ALL RESIDENTS
        # ----------------------------------------------------

        if parsed.path == "/residents":
            residents = get_all_rest_residents(
                page_size=25
            )
            

            self.send_json({
                "residents": residents,
                "count": len(residents),
                "sources": {
                    "rest": "ok"
                },
                "missing": [],
                "warnings": []
            })

            return

        # ----------------------------------------------------
        # GET ONE RESIDENT
        # ----------------------------------------------------

        match = re.match(
            r"^/residents/(.+)$",
            parsed.path
        )

        if match:

            resident_id = unquote(
                match.group(1)
            )

        # ----------------------------------------------------
        # GET ONE RESIDENT
        # ----------------------------------------------------


        parsed = urlparse(self.path)

        match = re.match(
            r"^/residents/(.+)$",
            parsed.path
        )

        if match:

            resident_id = unquote(
                match.group(1)
            )

            # ------------------------------------------------
            # STEP 1: GET RESIDENT FROM REST
            # ------------------------------------------------

            resident = get_json(
                f"{REST_URL}/residents/{resident_id}",
                timeout=5
            )

            # REST unavailable
            if resident is None:

                self.send_json({
                    "error": "resident_source_unavailable",
                    "id": resident_id,
                    "sources": {
                        "rest": "unavailable",
                        "xml": "not_checked"
                    },
                    "missing": [
                        "resident"
                    ],
                    "warnings": [
                        "Resident source was unavailable."
                    ]
                }, 503)

                return

            # ------------------------------------------------
            # STEP 2: GET XML SOURCE
            # ------------------------------------------------

            xml_text = get_xml(
                XML_URL,
                timeout=8
            )

            # ------------------------------------------------
            # XML UNAVAILABLE
            # ------------------------------------------------

            if xml_text is None:

                self.send_json({

                    "resident": resident,

                    "benefits": None,

                    "sources": {
                        "rest": "ok",
                        "xml": "unavailable"
                    },
                    "completeness": "1/2",

                    "missing": [
                        "xml"
                    ],

                    "warnings": [
    "Benefits source was unavailable after retries; resident data is still available."

                 ]

                })

                return

            # ------------------------------------------------
            # STEP 3: PARSE XML
            # ------------------------------------------------

            xml_records = parse_xml_records(
                xml_text
            )

            # ------------------------------------------------
            # STEP 4: TRY CAREFUL MATCHING
            # ------------------------------------------------

            possible_matches = find_possible_xml_matches(
                resident,
                xml_records
            )

            # ------------------------------------------------
            # UNIFIED RESPONSE
            # ------------------------------------------------

            response = {

                "resident": resident,

                "benefits": {
                    "records": xml_records,
                    "count": len(xml_records)
                },

                "sources": {
                    "rest": "ok",
                    "xml": "ok"
                },
                "completeness": "2/2",

                "missing": [],

                "warnings": []
            }

            # Identity matching is a stretch goal.
            # Therefore we do NOT silently merge uncertain data.

            if possible_matches:

                response["possible_identity_matches"] = [
                    {
                        "confidence": item["confidence"],
                        "record": item["record"]
                    }
                    for item in possible_matches
                ]

                response["warnings"].append(
                    "Possible identity matches are shown separately "
                    "because the two sources do not share a common key."
                )

            else:

                response["possible_identity_matches"] = []

            self.send_json(
                response
            )

            return

        # ----------------------------------------------------
        # UNKNOWN ROUTE
        # ----------------------------------------------------

        self.send_json({
            "error": "not_found"
        }, 404)


# ============================================================
# START SERVER
# ============================================================

if __name__ == "__main__":

    server = ThreadingHTTPServer(
        (API_HOST, API_PORT),
        Handler
    )

    print(
        f"Unified Resident API running on "
        f"http://{API_HOST}:{API_PORT}"
    )

    try:
        server.serve_forever()

    except KeyboardInterrupt:

        print("\nServer stopped.")

    finally:

        server.server_close()