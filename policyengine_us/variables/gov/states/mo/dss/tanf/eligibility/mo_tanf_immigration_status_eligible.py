from policyengine_us.model_api import *


class mo_tanf_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    default_value = True
    label = "Meets the Missouri Temporary Assistance citizenship and immigration rules"
    definition_period = MONTH
    documentation = (
        "Reads the annual years_since_us_entry as the years completed on "
        "January 1 and adds the months since then. Months before August 2003 "
        "are not screened, because the earlier rules are not modeled."
    )
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-040-00/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-040-05-05/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-040-05-10/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-040-05-15/",
    )
    defined_for = StateCode.MO

    def formula_2003_08_01(person, period, parameters):
        p = parameters(period).gov.states.mo.dss.tanf.immigration
        status = person("immigration_status", period.this_year).decode_to_str()
        at_entry = np.isin(status, p.no_waiting_period_statuses)
        after_wait = np.isin(status, p.waiting_period_statuses)
        years_on_january_1 = person("years_since_us_entry", period.this_year)
        months_elapsed = period.start.month - 1
        years = years_on_january_1 + months_elapsed / MONTHS_IN_YEAR
        # Inputs are stored in single precision.
        waited = np.round(years, 4) >= p.waiting_period
        exempt = person("mo_tanf_five_year_bar_exempt", period)
        return at_entry | (after_wait & (waited | exempt))
