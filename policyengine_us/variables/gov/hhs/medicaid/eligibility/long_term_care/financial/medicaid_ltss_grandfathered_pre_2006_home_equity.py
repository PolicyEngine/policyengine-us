from policyengine_us.model_api import *


class medicaid_ltss_grandfathered_pre_2006_home_equity(Variable):
    value_type = bool
    entity = Person
    label = "Grandfathered pre-2006 Medicaid LTSS home-equity exemption (DRA § 6014(b))"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a Medicaid LTSS beneficiary filed their application for "
        "medical assistance for long-term care services before January 1, "
        "2006 and has maintained uninterrupted eligibility since initial "
        "eligibility under that application (including an application filed "
        "in December 2005 with effective eligibility beginning January 2006; "
        "Deficit Reduction Act of 2005, P.L. 109-171 § 6014(b), 120 Stat. "
        "65; Arizona AHCCCS EPM MA705K.2; and implemented across states "
        "including Oklahoma, Kentucky, and Arkansas under AR DHS MS E-517 "
        "Exception 1). Note: federal DRA § 6014(b) uses the application "
        "filing date (before January 1, 2006) rather than the approval date. "
        "Defaults to false each month; callers modeling multi-month spells "
        "must set true only for months in which "
        "uninterrupted eligibility continues and omit or set false once a "
        "break in eligibility ends grandfathering."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-109publ171/html/PLAW-109publ171.htm",
        "https://epm.azahcccs.gov/epmplus/Policy/Chapter_700_Resources/705_Resource_Types/K_Home_Property.htm",
        "https://codeofarrules.arkansas.gov/Rules/PartDocument?partID=1333#page=188",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying across a break in eligibility.
        return False
