from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_family_resources_eligible import (
    family_heads,
    separate_family_test,
    within_limit,
)


class nd_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for North Dakota TANF due to resources"
    definition_period = MONTH
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=19"
    defined_for = StateCode.ND

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nd.dhs.tanf.resources.limit
        # SSI recipients and their own assets stay out of the household
        # (N.D.A.C. 75-02-01.2-37 and -40). The model doesn't know who owns the
        # real estate, or assets entered only for the unit, so those still count.
        person = spm_unit.members
        ssi = person("nd_tanf_receives_ssi", period)
        own_assets = add(
            person,
            period.this_year,
            ["bank_account_assets", "stock_assets", "bond_assets"],
        )
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year) - (
            spm_unit.sum(where(ssi, own_assets, 0))
        )
        real_estate_equity = spm_unit("nd_tanf_countable_real_estate_equity", period)
        # The table starts at one person. A unit with nobody left gets no grant.
        unit_size = max_(
            spm_unit("spm_unit_size", period.this_year) - spm_unit.sum(ssi), 1
        )
        combined = within_limit(cash_assets, real_estate_equity, unit_size, p)
        # Keep the existing cash-only test. Where separate families own
        # real estate, one family's excess cannot disqualify the others.
        head = family_heads(person, period.this_year)
        split = separate_family_test(real_estate_equity, spm_unit.sum(head))
        if not np.any(split):
            return combined
        passes = person.tax_unit("nd_tanf_family_resources_eligible", period)
        return where(split, spm_unit.any(head & passes), combined)
