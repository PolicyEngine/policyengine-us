def nh_anb_child(person, year):
    """Use blindness and assistance take-up to identify ANB child applicants."""
    return (
        person("is_child", year)
        & person("is_blind", year)
        & person("takes_up_ssi_if_eligible", year)
    )
