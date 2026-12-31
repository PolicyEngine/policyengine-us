from policyengine_us.model_api import *


class id_grocery_credit_qualifying_month(Variable):
    value_type = bool
    entity = Person
    label = "Qualifies for the Idaho grocery credit in the given month"
    definition_period = MONTH
    defined_for = StateCode.ID
    reference = (
        "https://law.justia.com/codes/idaho/2022/title-63/chapter-30/section-63-3024a/",
        "https://tax.idaho.gov/wp-content/uploads/forms/EFO00089/EFO00089_12-30-2022.pdf#page=7",
        "https://legislature.idaho.gov/statutesrules/idstat/Title63/T63CH30/SECT63-3024A/",
        "https://www.ecfr.gov/current/title-7/section-273.5#p-273.5(d)",
    )

    def formula(person, period, parameters):
        snap_received = (person.spm_unit("snap", period) > 0) | person.spm_unit(
            "receives_snap", period
        )
        # Section 63-3024A(5) looks at the person who receives assistance. An
        # ineligible student isn't in the SNAP household (7 CFR 273.5(d)).
        snap_received &= ~person("is_snap_ineligible_student", period)
        # Incarcerated people are not eligible for the grocery credit
        return ~person("is_incarcerated", period) & ~snap_received
