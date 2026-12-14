from policyengine_us.model_api import *


class ga_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Georgia TANF gross unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1530/",
    )
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        sources = parameters(period).gov.states.ga.dfcs.tanf.income.sources
        returning = person("ga_tanf_retains_job_and_expects_to_return", period)
        # Assume reported compensation excludes medical, legal and related
        # expenses paid outside the recipient's control (Chart 1530.1).
        compensation = person("workers_compensation", period)
        return add(person, period, sources.unearned) + where(returning, 0, compensation)
