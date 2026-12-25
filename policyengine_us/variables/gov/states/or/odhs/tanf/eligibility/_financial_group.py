def excluded_from_financial_group(person, period):
    # OAR 461-110-0530, TANF financial group (PDF page 3).
    return (
        (person("ssi", period) > 0)
        | person("receives_ssi", period)
        | person("or_tanf_excluded_caretaker", period)
    )
