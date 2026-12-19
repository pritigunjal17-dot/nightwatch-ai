
from statistics import mean


def analyze_website(records):
    """
    Analyze website monitoring records
    and identify possible incidents.
    """

    if not records:
        return {
            "incident": False,
            "severity": "None",
            "type": "No Data",
            "message": "No monitoring records available.",
            "recommendation": "Start monitoring this website."
        }

    # Records should be newest first
    latest = records[0]

    status = latest["status"]
    status_code = latest["status_code"]
    response_time = latest["response_time"]

    incident_type = None
    severity = "Low"
    message = ""
    recommendation = ""

    # 1. Website unavailable
    if status == "Offline":
        incident_type = "Website Unavailable"
        severity = "Critical"
        message = "The website could not be reached."
        recommendation = (
            "Check server availability, network connectivity "
            "and DNS configuration."
        )

    # 2. Server error
    elif status_code is not None and 500 <= status_code <= 599:
        incident_type = "Server Error"
        severity = "High"
        message = f"Server returned HTTP {status_code}."
        recommendation = (
            "Inspect server logs and investigate "
            "application or server-side errors."
        )

    # 3. Slow response
    elif response_time is not None and response_time > 1.5:
        incident_type = "Slow Response"
        severity = "Medium"
        message = (
            f"Response time is unusually high: "
            f"{response_time} seconds."
        )
        recommendation = (
            "Investigate server load, database queries "
            "and network latency."
        )

    # 4. Repeated failures
    recent_records = records[:3]

    failure_count = sum(
        1 for record in recent_records
        if record["status"] != "Online"
    )

    if failure_count >= 3:
        incident_type = "Repeated Failures"
        severity = "Critical"
        message = "The website has failed in its last three checks."
        recommendation = (
            "Investigate server availability and "
            "check recent application errors."
        )

    if incident_type is None:
        return {
            "incident": False,
            "severity": "None",
            "type": "Normal",
            "message": "Website is operating normally.",
            "recommendation": "Continue monitoring."
        }

    return {
        "incident": True,
        "severity": severity,
        "type": incident_type,
        "message": message,
        "recommendation": recommendation
    }
