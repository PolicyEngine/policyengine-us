from policyengine_us.model_api import *


class ga_tanf_deprivation_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets the Georgia TANF deprivation requirement"
    definition_period = MONTH
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1315/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1318/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1319/",
        "https://dfcs.georgia.gov/document/document/georgias-tanf-state-plan-renewal-fy2026pdf/download#page=27",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.deprivation
        person = spm_unit.members
        # Section 1315: with one parent in the home, the child is deprived
        # by the death or absence of the other. The tax unit head and spouse
        # stand in for the parents.
        parent = person("is_tax_unit_head_or_spouse", period.this_year)
        two_parents = spm_unit.sum(parent) > 1
        # Section 1318: disability benefits are prima facie evidence of
        # incapacity; a reported disability stands in for the worker's
        # observation and the medical evidence.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        incapacitated = (
            person("is_disabled", period.this_year)
            | receives_ssi
            | (add(person, period, p.incapacity.benefits) > 0)
        )
        # Section 1319: recent connection to the work force. The look-backs
        # of 4 weeks, 6 months and 12 months are read from the current
        # period.
        works_enough = (
            person("weekly_hours_worked", period.this_year)
            >= p.recent_connection.weekly_hours
        )
        monthly_earnings = person("ga_tanf_gross_earned_income", period)
        earned_enough = (
            monthly_earnings * p.recent_connection.earnings.months
            >= p.recent_connection.earnings.amount
        )
        receives_benefits = add(person, period, p.recent_connection.benefits) > 0
        # Chart 1319.1: an undocumented parent cannot supply the recent
        # connection.
        immigration_status = person("immigration_status", period.this_year)
        undocumented = (
            immigration_status == immigration_status.possible_values.UNDOCUMENTED
        )
        connected = (works_enough | earned_enough | receives_benefits) & ~undocumented
        # Section 1319 measures recent connection at application, so a
        # family already enrolled has established it.
        is_enrolled = spm_unit("is_tanf_enrolled", period)
        return (
            ~two_parents
            | spm_unit.any(parent & (incapacitated | connected))
            | is_enrolled
        )
