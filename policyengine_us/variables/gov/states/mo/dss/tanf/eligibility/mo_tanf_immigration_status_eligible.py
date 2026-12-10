from datetime import date

from policyengine_us.model_api import *


class mo_tanf_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Missouri Temporary Assistance citizenship and immigration rules"
    definition_period = MONTH
    documentation = (
        "Uses the annual years_since_us_entry input as elapsed time since US "
        "entry. Its default of five preserves eligibility when timing is "
        "unknown. Set mo_tanf_five_year_bar_exempt for a qualifying exception. "
        "COFA starts in March 2024 at the model's monthly resolution."
    )
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-040-00/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-040-05-05/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-040-05-10/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-040-05-15/",
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        return np.ones(person.count, dtype=bool)

    def formula_2003_08_01(person, period, parameters):
        status = person("immigration_status", period.this_year)
        types = status.possible_values
        additional = person("mo_tanf_additional_immigration_status", period)
        additional_types = additional.possible_values
        has_additional_status = additional != additional_types.NONE
        # The March 9, 2024 rule applies in the March benefit month.
        cofa = (additional == additional_types.COFA_CITIZEN) & (
            period.stop.date >= date(2024, 3, 9)
        )
        eligible_at_entry = where(
            has_additional_status,
            (additional == additional_types.AMERASIAN_IMMIGRANT)
            | (additional == additional_types.LPR_WITH_PRIOR_EXEMPT_STATUS)
            | (additional == additional_types.CANADIAN_BORN_AMERICAN_INDIAN)
            | (additional == additional_types.TRAFFICKING_VICTIM)
            | cofa,
            (status == types.CITIZEN)
            | (status == types.REFUGEE)
            | (status == types.ASYLEE)
            | (status == types.DEPORTATION_WITHHELD)
            | (status == types.CUBAN_HAITIAN_ENTRANT),
        )
        subject_to_wait = where(
            has_additional_status,
            additional == additional_types.BATTERED_IMMIGRANT,
            (status == types.LEGAL_PERMANENT_RESIDENT)
            | (status == types.PAROLED_ONE_YEAR)
            | (status == types.CONDITIONAL_ENTRANT),
        )
        years_since_entry = person("years_since_us_entry", period.this_year)
        exempt = person("mo_tanf_five_year_bar_exempt", period)
        return eligible_at_entry | (
            subject_to_wait & ((years_since_entry >= 5) | exempt)
        )
