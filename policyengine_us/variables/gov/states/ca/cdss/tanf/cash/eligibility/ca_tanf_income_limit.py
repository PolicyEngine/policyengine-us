from policyengine_us.model_api import *


class ca_tanf_income_limit(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs Minimum Basic Standard of Adequate Care"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/calworks/composition/minimum-basic-standard-of-adequate-care.html",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=20",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ca.cdss.tanf.cash.income.monthly_limit
        # Per MPP 82-832.1(d), SSI/SSP recipients are excluded from the AU.
        # NOTE: a unit with no AU members is ineligible (ca_tanf_eligible), so
        # the lookup is floored at one person to keep the table index valid.
        unit_size = spm_unit("ca_tanf_assistance_unit_size", period)
        au_size = max_(min_(unit_size, p.max_au_size), 1)
        additional_people = max_(unit_size - p.max_au_size, 0)
        region1 = spm_unit.household("ca_tanf_region1", period)

        main_limit = where(region1, p.region1.main[au_size], p.region2.main[au_size])
        increase_per_additional_person = where(
            region1, p.region1.additional, p.region2.additional
        )

        monthly_limit = main_limit + increase_per_additional_person * additional_people
        return monthly_limit * MONTHS_IN_YEAR
