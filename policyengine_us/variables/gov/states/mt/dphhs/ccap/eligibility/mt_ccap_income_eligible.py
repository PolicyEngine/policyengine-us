from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class mt_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Income eligible for Montana Best Beginnings Child Care Scholarship"
    definition_period = MONTH
    defined_for = StateCode.MT
    reference = (
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.80.202",
        "https://dphhs.mt.gov/assets/ecfsd/childcare/policymanual/SlidingFeeScale07012023.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mt.dphhs.ccap.income
        year = period.this_year
        variable = "mt_ccap_countable_income"
        assessment = spm_unit.entity.get_variable(variable)
        if (
            assessment.adds
            != "gov.states.mt.dphhs.ccap.income.countable_income.sources"
            or assessment.is_neutralized
            or getattr(parameters(period).gov.abolitions, variable, False)
            or has_input_for_period(spm_unit.simulation, variable, period)
        ):
            annual_income = to_cents(spm_unit(variable, period)) * MONTHS_IN_YEAR
        else:
            # Monthly totals can lose a cent a year. Recover each earner's
            # cents before combining the annual sources.
            income = 0
            for source in p.countable_income.sources:
                if has_input_for_period(spm_unit.simulation, source, period):
                    amount = to_cents(spm_unit.members(source, period)) * MONTHS_IN_YEAR
                else:
                    amount = to_cents(spm_unit.members(source, year))
                income = income + spm_unit.sum(amount)
            annual_income = to_cents(income)
        fpg = spm_unit("spm_unit_fpg", year)
        # ARM 37.80.202(1): initial eligibility for income below 150% FPG (first-
        # time applicant). ARM 37.80.202(2): graduated eligibility for non-TANF
        # households at annual redetermination, income below 185% FPG. We proxy "at
        # redetermination / continuing recipient" with the mt_ccap_enrolled input;
        # first-time applicants (the default) use the 150% initial limit.
        #
        # NOTE on the ARM (185%) vs operational Sliding Fee Scale (200% "EXIT")
        # ceiling: the published scale runs its graduated tier to 200% FPG, but
        # ARM 37.80.202(2)'s rule text caps graduated eligibility at 185% FPG. We
        # follow the ARM rule text (gov.states.mt.dphhs.ccap.income.fpg_limit.
        # graduated = 1.85). Raising it to 2.0 to match the operational scale is a
        # policy question pending DPHHS confirmation, so it is documented, not
        # changed. The copay scale retains its 190/195/200% brackets to mirror the
        # published table even though they are unreachable at the 185% ceiling.
        #
        # FPG uses an exclusive `<` ("below" in the ARM text); the 85% SMI overlay
        # below uses `<=` because 45 CFR 98.20(a)(2) frames it as remaining "at or
        # below" 85% SMI. The two comparators intentionally differ.
        enrolled = spm_unit("mt_ccap_enrolled", period)
        fpg_rate = where(enrolled, p.fpg_limit.graduated, p.fpg_limit.initial)
        fpg_eligible = annual_income < round_up_to_cents(
            fpg.astype(np.float64) * fpg_rate
        )
        # 85% SMI ineligibility overlay (45 CFR 98.20(a)(2) / Sliding Fee Scale).
        # With the 185% FPG ceiling the FPG limit binds first for all but the
        # largest households, so this rarely controls eligibility.
        if has_input_for_period(spm_unit.simulation, "hhs_smi", year):
            annual_smi = spm_unit("hhs_smi", year).astype(np.float64)
        else:
            size = spm_unit("spm_unit_size", year)
            state = spm_unit.household("state_code_str", year)
            annual_smi = smi(size, state, year, parameters)
        smi_eligible = annual_income <= round_down_to_cents(
            annual_smi * p.income_limit_smi_rate
        )
        income_eligible = fpg_eligible & smi_eligible
        # TANF cash-assistance families are categorically income eligible (TANF
        # child care pathway; their income is far below the FPG limits regardless).
        tanf_enrolled = spm_unit("is_tanf_enrolled", period)
        return income_eligible | tanf_enrolled
