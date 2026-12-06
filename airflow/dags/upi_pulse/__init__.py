"""Extract-and-land code for the UPI Pulse warehouse.

Everything here is plain Python with no Airflow imports, so it can be unit
tested without an Airflow installation. The DAG in ``upi_pulse_elt.py`` only
wires these functions to connections and schedules them.
"""
