from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip.income._budget import (
    independent_budgets,
)


class ia_fip_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Iowa FIP resources eligible"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=18",
        "https://www.legis.iowa.gov/docs/iac/rule/441.41.26.pdf",
        "https://www.legis.iowa.gov/docs/iac/chapter/01-14-1998.441.41.pdf#page=20",
        # Iowa Code 239B.2(2) and 239B.7(7), PDF pages 2, 7
        "https://www.legis.iowa.gov/docs/ico/chapter/239B.pdf#page=2",
        "https://hhs.iowa.gov/sites/default/files/4-D.pdf#page=4",
    )

    # The edition of December 31, 1997 already prints the real estate and
    # returning-applicant provisions. Its filing history includes amendments that
    # took effect in 1998, so it does not show when they took effect. This formula
    # starts in January 1998, the first month after that edition, because no source
    # dates the provisions earlier.
    def formula_1998_01_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ia.dhs.fip.resources
        current_recipient = spm_unit("is_tanf_enrolled", period) | spm_unit.any(
            spm_unit.members("ia_fip_is_recipient", period)
        )
        # 441-41.26(1)"e" looks at the month before the month of application, which
        # is earlier than last month when the unit applied before this month.
        months_since_application = max_(
            spm_unit("ia_fip_months_since_application", period), 0
        )
        recipient_before_application = np.zeros_like(current_recipient)
        for months in np.unique(months_since_application):
            recipient_in_month = spm_unit.any(
                spm_unit.members("ia_fip_is_recipient", period.offset(-1 - int(months)))
            )
            recipient_before_application |= (
                months_since_application == months
            ) & recipient_in_month
        limit = where(
            current_recipient | recipient_before_application,
            p.recipient_limit,
            p.applicant_limit,
        )
        cash_assets = max_(spm_unit("spm_unit_cash_assets", period.this_year), 0)
        available_equity = spm_unit.members(
            "ia_fip_available_real_estate_equity", period
        )
        exempt_equity = spm_unit.members("ia_fip_exempt_real_estate_equity", period)
        equity = max_(available_equity - max_(exempt_equity, 0), 0)
        if period.start.date >= date(2025, 7, 1):
            # 441-41.26(2)"c" and "d". Keep an undivided cash entry when
            # the balances by owner do not account for the unit total.
            person = spm_unit.members
            role = person("ia_fip_caretaker_role", period)
            excluded = person("ia_fip_excluded_for_ssi", period) | (
                (role == role.possible_values.STEPPARENT)
                & ~person("ia_fip_group_member", period)
            )
            balances = add(
                person,
                period.this_year,
                ["bank_account_assets", "stock_assets", "bond_assets"],
            )
            # A total supplied for another home leaves zero here even
            # when the people in this home report their own balances.
            total = spm_unit.sum(balances).astype(np.float32)
            known = (cash_assets == 0) | (total == cash_assets)
            cash_assets = where(
                known,
                max_(spm_unit.sum(~excluded * balances), 0),
                cash_assets,
            )
            equity = ~excluded * equity
        countable_equity = spm_unit.sum(equity)
        # Compare balances at cent precision.
        eligible = np.round(cash_assets + countable_equity, 2) <= limit
        groups = independent_budgets(
            spm_unit, period, parameters(period).gov.states.ia.dhs.fip
        )
        if groups is None:
            return eligible
        return groups.passes(spm_unit, groups.resources, eligible)

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ia.dhs.fip.resources
        current_recipient = spm_unit("is_tanf_enrolled", period)
        limit = where(
            current_recipient,
            p.recipient_limit,
            p.applicant_limit,
        )
        resources = spm_unit("spm_unit_cash_assets", period.this_year)
        return resources <= limit
