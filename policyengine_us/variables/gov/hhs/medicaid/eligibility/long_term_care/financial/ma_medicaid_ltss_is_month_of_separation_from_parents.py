from policyengine_us.model_api import *


class ma_medicaid_ltss_is_month_of_separation_from_parents(Variable):
    value_type = bool
    entity = Person
    label = "Massachusetts unmarried minor is in month of separation from parents"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Whether an unmarried Massachusetts institutional applicant under age "
        "18 is in the calendar month of admission/separation from the parental "
        "home. Under M.G.L. c. 118E § 25 (disregarding parental income and "
        "resource deeming for institutionalized minors while still counting "
        "income and assets actually contributed by a parent, regardless of the "
        "130 CMR 520.002(B)(3) administrative calendar-month lag; logged as "
        "us-ma:medicaid-ltss-separation-month-parental-deeming), the screen "
        "follows the statute and continues routing the minor to "
        "INSTITUTIONAL_MEDICALLY_NEEDY. Resets to False in unspecified months."
    )
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXVII/Chapter118E/Section25",
        "https://www.sec.state.ma.us/reg_pub/pdf/100/130520.pdf#page=2",
    )

    def formula(person, period, parameters):
        return False
