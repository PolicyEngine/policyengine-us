from policyengine_us.model_api import *
from policyengine_us.tools.or_tanf_standards import or_tanf_support_child


class or_tanf_child_support_unsettled(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Oregon TANF adult collections for children with different income treatment"
    documentation = (
        "Annual support on an adult cannot identify the child when the children "
        "belong to different groups in any month. Enter it on the child to "
        "apply that child's treatment."
    )
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-145-0080",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-110-0530",
    )
    defined_for = StateCode.OR

    def formula_2017_01_01(spm_unit, period, parameters):
        person = spm_unit.members
        child = or_tanf_support_child(person, period, parameters)
        collected = spm_unit.any(
            ~child & (person("child_support_received", period) > 0)
        )
        candidates = collected & (spm_unit.sum(child) > 1)
        mixed = np.zeros_like(candidates, dtype=bool)
        for month in period.get_subperiods(MONTH):
            if month.start.date < date(2017, 4, 1):
                continue
            if not np.any(candidates & ~mixed):
                break
            excluded = person("or_tanf_excluded_from_financial_group", month)
            qualified = person("or_tanf_citizenship_eligible_person", month)
            in_need = child & ~excluded
            mixed |= spm_unit.any(child & excluded) & spm_unit.any(in_need)
            mixed |= spm_unit.any(in_need & qualified) & spm_unit.any(
                in_need & ~qualified
            )
        return candidates & mixed
