from policyengine_us.model_api import *


def is_tanf_parent(person, period):
    year = period.this_year
    # A minor parent can lack a tax head role, and a dependent student
    # filing separately can have one. Use the same roles for work and payment.
    filer = person("is_tax_unit_head_or_spouse", year)
    minor_parent = person("is_child", year) & person("is_parent", year)
    return (filer | minor_parent) & ~person("mt_tanf_eligible_child", period)


class mt_tanf_payment_eligible_parent(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible parent for Montana Temporary Assistance for Needy Families (TANF) payment"
    reference = "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.208"
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        eligible_requirements = person("mt_tanf_payment_eligible_requirements", period)
        return is_tanf_parent(person, period) & eligible_requirements
