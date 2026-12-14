from policyengine_us.model_api import *


class is_snap_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Person is eligible for SNAP due to immigration status"
    definition_period = MONTH
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2015/#f",
        "https://uscode.house.gov/us/usc/t8/s1612/",
        "https://www.ecfr.gov/current/title-7/section-273.4#p-273.4(a)(6)",
        "https://www.fns.usda.gov/snap/obbb-alien-eligibility",
    )

    def formula(person, period, parameters):
        immigration_status = person("immigration_status", period.this_year)
        immigration_status_str = immigration_status.decode_to_str()

        p = parameters(period).gov.usda.snap.eligibility
        federal_eligible = np.isin(
            immigration_status_str,
            p.eligible_immigration_statuses,
        )
        ca_eligible = person("ca_snap_immigration_status_eligible", period)
        # 8 USC 1612(a) and 7 CFR 273.4(a)(6) apply on top of the 7 USC
        # 2015(f) status list, including in California during its delayed
        # implementation of P.L. 119-21 sec. 10108 (CDSS ACL 25-92).
        waiting_period = person("meets_snap_qualified_alien_waiting_period", period)
        return (federal_eligible | ca_eligible) & waiting_period
