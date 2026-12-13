from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
)


class il_tanf_countable_railroad_benefits(Variable):
    value_type = float
    entity = Person
    label = "Illinois TANF countable railroad retirement benefits"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IL
    reference = (
        "https://idjj.illinois.gov/content/dam/soi/en/web/idjj/documents/register-volume45-issue-29.pdf#page=419",
        "https://www.dhs.state.il.us/page.aspx?item=15286",
    )

    def formula(person, period, parameters):
        railroad = max_(
            person("railroad_benefits_excluding_prior_lump_sums", period), 0
        )
        disability = max_(person("railroad_disability_benefits", period), 0)
        ssi_payment_level = parameters(period).gov.ssa.ssi.amount.individual
        disability_disregard = min_(min_(disability, railroad), ssi_payment_level)
        # PM 08-01-07-c: "only applies to a parent of a child included in the
        # TANF unit". Parent ids, is_parent or own_children_in_household
        # identify the parent. Without them, the full annuity counts.
        year = period.this_year
        parent = is_parent_of_child_in_spm_unit(
            person, year, person("il_tanf_payment_eligible_child", period)
        )
        return railroad - where(parent, disability_disregard, 0)
