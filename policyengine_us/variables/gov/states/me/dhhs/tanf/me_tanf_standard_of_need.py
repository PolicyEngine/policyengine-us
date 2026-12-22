from policyengine_us.model_api import *


class me_tanf_standard_of_need(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine TANF standard of need"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.mainelegislature.org/legis/statutes/22/title22sec3762.html",
        "https://www.law.cornell.edu/regulations/maine/10-144-C-M-R-ch-331-app-Charts",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2026-08/TANF%20127A%20Rule%20Pages%20%28Clean%29.pdf#page=4",
    )
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        # Per 10-144 C.M.R. Chapter 331, Appendix Charts (Table 2)
        p = parameters(period).gov.states.me.dhhs.tanf
        unit_size = spm_unit("me_tanf_assistance_unit_size", period)

        # Cap at max unit size, then add incremental for larger households
        max_size = p.max_unit_size
        capped_size = clip(unit_size, 1, max_size)
        additional_members = max_(unit_size - max_size, 0)

        # Look up base amount
        base_amount = p.standard_of_need.amount[capped_size]
        if p.child_only_chart_available:
            child_only = spm_unit("me_tanf_child_only", period)
            base_amount = where(
                child_only,
                p.standard_of_need.child_only_amount[capped_size],
                base_amount,
            )

        # Add incremental amount for households larger than max size
        incremental = additional_members * p.standard_of_need.additional_person

        # When everyone receives SSI, nobody is left to assist.
        return where(unit_size > 0, base_amount + incremental, 0)
