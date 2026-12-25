from policyengine_us.model_api import *


class mt_tanf_gross_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Montana Temporary Assistance for Needy Families (TANF) gross earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.mt.gov/gateway/ruleno.asp?RN=37.78.415",
        "https://rules.mt.gov/gateway/ruleno.asp?RN=37.78.103",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF502.12.23.pdf#page=2",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.208",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF501.12.23.pdf#page=2",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF502.12.23.pdf#page=5",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        sources = parameters(period).gov.states.mt.dhs.tanf.income.sources
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        excluded = receives_ssi | person("is_in_foster_care", period)
        return where(excluded, 0, add(person, period, sources.earned))

    # Model coverage starts in calendar 2023, the year of the TANF 502-1
    # manual used here. The manual does not establish the adoption date.
    def formula_2023_01_01(person, period, parameters):
        earnings = mt_tanf_gross_earned_income_person.formula(
            person, period, parameters
        )
        child = person("mt_tanf_eligible_child", period)
        attendance = person("mt_tanf_school_attendance", period)
        status = attendance.possible_values
        # TANF 502-1 requires elementary or high school attendance. Equivalent
        # training alone can qualify a child for the unit but not this exclusion.
        attending = where(
            attendance == status.USE_ANNUAL,
            person("is_in_k12_school", period.this_year),
            attendance != status.NONE,
        )
        return where(child & attending, 0, earnings)
