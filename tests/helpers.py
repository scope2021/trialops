def eligible_subject(**overrides):
    base = {
        "usubjid": "TOPS-ONC-201-001",
        "age": 62,
        "sex": "F",
        "ecog": 0,
        "anc": 2.8,
        "platelets": 180,
        "crcl": 78.0,
        "prior_cpi": False,
        "cpi_washout_days": 0,
    }
    base.update(overrides)
    return base
