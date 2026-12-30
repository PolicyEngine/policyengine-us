from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


class co_ccap_eligible(Variable):
    value_type = float
    entity = SPMUnit
    label = "Eligible for Colorado Child Care Assistance Program"
    documentation = (
        "Report application and redetermination in their actual months. "
        "An earlier eligibility input can record a current authorization. "
        "A reported decision continues until the next review or eligibility input. "
        "An approval ends earlier in the first month with income above the "
        "redetermination limit, and only a new review or input restores it. "
        "Once a family reports co_ccap_child_has_authorized_care for a month, that "
        "input tracks its case instead. A later month without authorized care is a "
        "new application, or a closed case if both review flags are false. "
        "An application or redetermination reported for a month before 2015 has no "
        "effect, because the income limits start in January 2015. Report an approval "
        "from before then as an eligibility input."
    )
    reference = (
        # 8 CCR 1403-1 3.114 and 3.125(Q), PDF pages 60-61, 90-91
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=60",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=90",
        # PDF pages 17, 19 and 31
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=11042&fileName=8%20CCR%201403-1#page=17",
    )
    definition_period = MONTH
    defined_for = StateCode.CO

    def formula(spm_unit, period, parameters):
        entry = "co_ccap_is_in_entry_process"
        redetermination = "co_ccap_is_in_re_determination_process"
        authorization = "co_ccap_eligible"
        care = "co_ccap_child_has_authorized_care"
        simulation = spm_unit.simulation
        reported = {
            name: {
                month
                for month in simulation.get_holder(name).get_input_periods(
                    simulation.branch_name
                )
                if month.start <= period.start
                and has_input_for_period(simulation, name, month)
            }
            for name in (entry, redetermination, authorization, care)
        }
        in_entry_process = spm_unit(entry, period)
        in_re_determination_process = spm_unit(redetermination, period)
        authorized_care = spm_unit.any(spm_unit.members(care, period))
        ongoing = ~(in_entry_process | in_re_determination_process) & authorized_care
        # With no review history, evaluate the household as a current applicant
        # unless a child has authorized care.
        current = (
            (in_entry_process & spm_unit("co_ccap_entry_eligible", period))
            | (
                in_re_determination_process
                & spm_unit("co_ccap_re_determination_eligible", period)
            )
            | ongoing
        )
        eligible = current
        has_decision = spm_unit.filled_array(False)
        decision_months = (
            reported[entry] | reported[redetermination] | reported[authorization]
        )
        first = min(decision_months, default=period)
        later_months = (
            MONTHS_IN_YEAR * (period.start.year - first.start.year)
            + period.start.month
            - first.start.month
        )
        for month in [first.offset(n, MONTH) for n in range(later_months + 1)]:
            # Income above 85% of state median income ends an approval between
            # reviews (3.114(A)(1)). The limit has no value before the first
            # modeled year.
            if has_decision.any() and month.start.year >= FIRST_MODELED_YEAR:
                within_limit = spm_unit(
                    "co_ccap_re_determination_income_eligible", month
                )
                eligible = where(has_decision, eligible & within_limit, eligible)
            if month not in decision_months:
                continue

            if month in reported[authorization]:
                authorized = spm_unit(authorization, month) > 0
                has_decision = has_decision | authorized
                eligible = where(has_decision, authorized, eligible)
                continue

            # Before the first modeled year there are no limits to decide an
            # application or redetermination with, so it leaves the case as it is.
            if month.start.year < FIRST_MODELED_YEAR:
                continue

            in_entry = month in reported[entry] and spm_unit(entry, month)
            in_redetermination = month in reported[redetermination] and spm_unit(
                redetermination, month
            )
            reviewed = in_entry | in_redetermination
            decision = where(
                in_redetermination,
                spm_unit("co_ccap_re_determination_eligible", month),
                spm_unit("co_ccap_entry_eligible", month),
            )
            has_decision = has_decision | reviewed
            eligible = where(reviewed, decision, eligible)

        # A family that reports authorized care also reports when it ends. An
        # earlier decision doesn't outlast a case that the county has closed.
        reports_care = spm_unit.filled_array(False)
        for month in reported[care]:
            reports_care = reports_care | spm_unit.any(spm_unit.members(care, month))
        return where(reports_care, current, eligible)
