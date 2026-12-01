from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


class co_ccap_eligible(Variable):
    value_type = float
    entity = SPMUnit
    label = "Eligible for Colorado Child Care Assistance Program"
    documentation = (
        "Report application and redetermination in their actual months. "
        "An earlier eligibility input can record a current authorization. "
        "A reported decision continues until the next review or eligibility input."
    )
    reference = (
        # 8 CCR 1403-1 3.124(Q), PDF pages 90-91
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
        simulation = spm_unit.simulation
        reported = {
            name: {
                month
                for month in spm_unit.get_holder(name).get_input_periods(
                    simulation.branch_name
                )
                if month.start <= period.start
                and has_input_for_period(simulation, name, month)
            }
            for name in (entry, redetermination, authorization)
        }
        # With no review history, evaluate the household as a current applicant.
        eligible = (
            spm_unit(entry, period) & spm_unit("co_ccap_entry_eligible", period)
        ) | (
            spm_unit(redetermination, period)
            & spm_unit("co_ccap_re_determination_eligible", period)
        )
        has_decision = spm_unit.filled_array(False)
        for month in sorted(set.union(*reported.values())):
            if month in reported[authorization]:
                authorized = spm_unit(authorization, month) > 0
                has_decision = has_decision | authorized
                eligible = where(has_decision, authorized, eligible)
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
        return eligible
