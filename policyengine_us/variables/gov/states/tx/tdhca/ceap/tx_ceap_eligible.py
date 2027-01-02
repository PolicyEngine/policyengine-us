from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import liheap_smi_limit
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
    reported,
)
from policyengine_us.variables.gov.states.tx.tdhca.ceap.tx_ceap import (
    ceap_fpg,
    ceap_qualified,
)


class tx_ceap_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Texas Comprehensive Energy Assistance Program (CEAP)"
    documentation = (
        "A household that receives SNAP when the state decides qualifies "
        "whatever its income. The month of the decision isn't an entry. A "
        "household with reported SNAP receipt or a modeled SNAP payment in "
        "every month of the year therefore qualifies, and one without any "
        "doesn't qualify through SNAP. For one that receives SNAP in some "
        "months only, December's SNAP eligibility decides, without Texas's "
        "rule on zero allotments."
    )
    definition_period = YEAR
    defined_for = StateCode.TX
    reference = (
        "https://www.law.cornell.edu/uscode/text/8/1611",
        "https://www.federalregister.gov/documents/1998/08/04/98-20491/personal-responsibility-and-work-opportunity-reconciliation-act-of-1996-prwora-interpretation-of",
        # FY 2023 State Plan §1.4, means-tested veterans programs.
        "https://liheapch.acf.gov/docs/2023/state-plans/TX_Plan_2023.pdf#page=4",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap94-subchapII-sec8624.pdf#page=1",
        # FY 2024 State Plan, PDF pages 7 and 9.
        "https://www.tdhca.texas.gov/sites/default/files/community-affairs/ceap/docs/24-LIHEAP-Plan.pdf#page=7",
        "https://www.tdhca.texas.gov/sites/default/files/community-affairs/docs/25-LIHEAP-Plan-DRAFT_0.pdf",
        # State plans §1.4 and 10 TAC 6.307(b)(2), (g) and 6.309(c)-(d).
        "https://liheapch.acf.gov/docs/2026/state-plans/TX_Plan_2026.pdf#page=5",
        "https://www.law.cornell.edu/regulations/texas/10-Tex-Admin-Code-SS-6-307",
        "https://www.law.cornell.edu/regulations/texas/10-Tex-Admin-Code-SS-6-309",
        "https://liheapch.acf.gov/docs/2026/state-plans/TX_Plan_2026.pdf#page=9",
        "https://liheapch.acf.gov/docs/2027/state-plans/TX_Plan_2027.pdf#page=9",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.tx.tdhca.ceap
        p_hhs = parameters(period).gov.hhs.liheap

        income = spm_unit("tx_ceap_countable_income", period)

        # FPG-based limit (always applies)
        qualified = ceap_qualified(spm_unit, period, parameters)
        fpg = ceap_fpg(spm_unit, period, parameters, qualified)
        fpg_limit = fpg * p.income_limit

        # uses_smi_threshold is true through 2024. The FY 2025 plan
        # drops the median income test in Section 2.1.
        uses_smi = p.uses_smi_threshold
        smi_limit = 0
        if uses_smi:
            # Match ceap_fpg's full household size through 2023.
            full_smi_limit = spm_unit("hhs_smi", period) * p_hhs.smi_limit
            smi_limit = full_smi_limit
            if period.start.year >= 2024:
                # 10 TAC 6.309(c)(2) counts only qualified members.
                size = spm_unit.sum(qualified)
                mixed = (size > 0) & spm_unit.any(~qualified)
                if np.any(mixed):
                    state = spm_unit.household("state_code_str", period)
                    smi_limit = where(
                        mixed,
                        liheap_smi_limit(
                            size, state, p_hhs.smi_limit, period, parameters
                        ),
                        full_smi_limit,
                    )

        income_limit = max_(fpg_limit, smi_limit)
        income_eligible = income <= income_limit

        # Categorical eligibility per 42 USC 8624(b)(2)(A)
        # and FY 2024 State Plan Section 1.4
        tanf = spm_unit("is_tanf_enrolled", period.first_month)
        # SNAP counts when the household receives it at the decision, whose
        # month isn't an entry. Receipt in every month settles it, and so does
        # receipt in none.
        first_month = period.first_month
        simulation = spm_unit.simulation
        reports = simulation.get_holder("receives_snap").get_input_periods(
            simulation.branch_name
        )
        monthly_snap = []
        for month in period.get_subperiods(MONTH):
            received = np.round(spm_unit("snap", month), 2) > 0
            # A yearly report covers all twelve months. Ignore carried values.
            report_period = month if month in reports else period
            if report_period in reports:
                report = spm_unit("receives_snap", report_period)
                # If anyone in the run has a yearly entry, Core stores another
                # household's January entry for the later months too. Read each
                # household's own entry for the month, or else for the year.
                entries = entered_values(spm_unit, "receives_snap", month)
                if entries is not None and any(e is not None for e in entries):
                    report = np.array(
                        [str(e).lower() in ("true", "1", "1.0") for e in entries]
                    )
                received = received | report
            monthly_snap.append(received)

        # For partial years, keep a December decision that this household
        # entered. Otherwise use December eligibility before Texas's
        # zero-allotment rule.
        december = first_month.offset(11)
        december_eligible = where(
            reported(spm_unit, "is_snap_eligible", december),
            spm_unit("is_snap_eligible", december),
            spm_unit("is_snap_eligible_before_allotment_requirement", december),
        )
        snap = np.all(monthly_snap, axis=0) | (
            np.any(monthly_snap, axis=0) & december_eligible
        )
        # SSI categorical eligibility means receipt of SSI payments, so use
        # the computed benefit or the reported-receipt flag. is_ssi_eligible
        # omits the SSI income test and would qualify high-income households.
        person = spm_unit.members
        # A payment or reported receipt in any month of the year qualifies.
        # receives_ssi is a monthly flag: read each month explicitly rather
        # than requesting an annual aggregate, which would cache a summed value
        # under the annual key and change what other formulas read.
        monthly_receipt = [
            person("receives_ssi", first_month.offset(month_offset))
            for month_offset in range(12)
        ]
        reported_any_month = np.any(monthly_receipt, axis=0)
        receives_ssi = (add(person, period, ["ssi"]) > 0) | reported_any_month
        ssi = spm_unit.any(receives_ssi)
        categorically_eligible = tanf | snap | ssi
        # FY 2023 plan §§1.4 and 1.6 include means-tested veterans
        # programs a year before the pension exclusion from income.
        if period.start.year >= 2023:
            pension = person("receives_veterans_pension", period)
            categorically_eligible = categorically_eligible | spm_unit.any(
                qualified & pension
            )

        # 8 USC 1611(a) requires a qualified recipient in every year.
        # HHS listed LIHEAP as a federal public benefit on August 4, 1998
        # (63 FR 41658).
        return spm_unit.any(qualified) & (income_eligible | categorically_eligible)
