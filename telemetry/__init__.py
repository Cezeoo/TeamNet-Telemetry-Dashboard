"""
TeamNet - Device Health & Telemetry Alerting Dashboard
IT26210 (DEVASC) Alternative Assessment, Group 9

Package layout:
  config.py          settings from .env and thresholds.json
  netconf_client.py  talks to the router over NETCONF (port 830)
  parser.py          turns the router's XML replies into Python data
  alerts.py          compares the data against thresholds
  dashboard.py       prints the coloured dashboard
  webex.py           posts alerts to a Webex Teams room (REST over HTTPS)
"""

__version__ = "1.0.0"
