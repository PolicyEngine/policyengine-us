from policyengine_us.model_api import *


class la_general_relief_countable_railroad_benefits(Variable):
    value_type = float
    entity = Person
    label = "Railroad benefits counted by Los Angeles County General Relief"
    unit = USD
    definition_period = MONTH
    defined_for = "in_la"
    reference = "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/gr/income/income.html"

    def formula(person, period, parameters):
        # Section 44-101 counts none of the income of a person in the home who
        # receives public assistance, "e.g., SSI/SSP, CAPI, CalWORKs". The model
        # holds CAPI and CalWORKs for the SPM unit, so either one covers every member.
        receives_calworks = (person.spm_unit("tanf", period) > 0) | person.spm_unit(
            "receives_tanf", period
        )
        receives_capi = person.spm_unit("ca_capi", period) > 0
        railroad = person("railroad_benefits_excluding_ssi_recipients", period)
        return where(receives_calworks | receives_capi, 0, railroad)
