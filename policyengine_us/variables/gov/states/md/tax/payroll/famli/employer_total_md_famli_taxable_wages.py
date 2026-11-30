from policyengine_us.model_api import *


class employer_total_md_famli_taxable_wages(Variable):
    value_type = float
    entity = Person
    label = "Employer total Maryland FAMLI taxable wages"
    documentation = (
        "Sum of Maryland FAMLI covered wages, capped at the annual Social "
        "Security wage base for each employee of the employer. Defaults to "
        "the employer's total Social Security taxable earnings. Supply this "
        "input directly when Maryland covered wages differ from that proxy."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.MD
    reference = "https://regs.maryland.gov/us/md/exec/comar/09.42.02.04"

    def formula(person, period, parameters):
        return person("employer_total_taxable_earnings_for_social_security", period)
