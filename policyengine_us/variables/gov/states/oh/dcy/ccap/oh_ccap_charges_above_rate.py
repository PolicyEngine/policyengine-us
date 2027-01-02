from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.hhs.ccdf.child_care_charges_providers_absorb import (
    subsidy_in_effect,
)
from policyengine_us.variables.gov.states.oh.dcy.ccap.oh_ccap_covered_childcare_charges import (
    covered_childcare_charge,
)


class oh_ccap_charges_above_rate(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    defined_for = "oh_ccap_eligible"
    label = "Ohio publicly funded child care charges above the payment rate"
    documentation = (
        "What each child's provider charges above Ohio's payment rate and may "
        "not ask the family to pay. The family still owes its copay, up to the "
        "children's charges. Only charges entered child by child count. If "
        "Ohio pays nothing, oh_ccap_enrolled says whether the family is in the "
        "program. An entered payment, or an entered yearly subsidy that "
        "differs from the calculated one, leaves nothing to absorb. The model "
        "reads every entered charge as authorized care."
    )
    reference = (
        # Paragraph (M)(2)
        "https://codes.ohio.gov/ohio-administrative-code/rule-5180:6-1-10",
        # Paragraph (H)
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5180/6/1/5180$6-1-05_20260801.pdf#page=2",
    )

    def formula(spm_unit, period, parameters):
        in_effect = all(
            subsidy_in_effect(spm_unit, name, period, parameters)
            for name in ("oh_ccap", "oh_child_care_subsidies")
        )
        # An entered payment doesn't say which charges it covers.
        if not in_effect or has_input_for_period(
            spm_unit.simulation, "oh_ccap", period
        ):
            return spm_unit.filled_array(0)
        person = spm_unit.members
        charge = covered_childcare_charge(person, period)
        rate = person("oh_ccap_rate_with_addons", period)
        above_rate = spm_unit.sum(max_(charge - rate, 0))
        # 5180:6-1-05(H): the family owes its copay or the cost of care,
        # whichever is lower.
        copay = spm_unit("oh_ccap_copay", period)
        above_copay = max_(spm_unit.sum(charge) - copay, 0)
        in_program = (spm_unit("oh_ccap", period) > 0) | spm_unit(
            "oh_ccap_enrolled", period
        )
        # An entered yearly subsidy that differs from these payments doesn't say
        # which months it covers. Less than a dollar is rounding.
        year = period.this_year
        payments = add(spm_unit, year, ["oh_ccap", "oh_ccvp"])
        agrees = np.abs(spm_unit("child_care_subsidies", year) - payments) < 1
        return where(in_program & agrees, min_(above_rate, above_copay), 0)
