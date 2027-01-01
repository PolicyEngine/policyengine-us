from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap._income_schedule import (
    month_average,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_rate import (
    rates_in_parts,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_family_share import (
    shares_in_parts,
)


def assign_share(person, period, rate, share):
    """The part of the family's share that each payable child's rate takes.

    The child who is youngest in the month comes first.
    """
    spm_unit = person.spm_unit
    age = person("age_in_month", period)
    payable = person("vt_ccfap_payable_child", period)
    order = person.get_rank(spm_unit, age, payable & (rate > 0))
    remaining = max_(share, 0)
    assigned = np.zeros_like(rate)
    for position in range(int(np.max(order, initial=-1)) + 1):
        is_next = order == position
        taken = min_(remaining, spm_unit.sum(rate * is_next))
        assigned = where(is_next, taken, assigned)
        remaining = remaining - taken
    return assigned


class vt_ccfap_assigned_family_share(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    defined_for = "vt_ccfap_payable_child"
    label = "Vermont CCFAP family share assigned to the child's provider"
    reference = (
        # PDF pages 10 and 12
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/Benefits/CCFAP-Family-Booklet.pdf#page=10",
        # Section B(2), effective September 15, 2025
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD.1050-Child-Care-Authorizations-and-Certificates.pdf#page=3",
        # Blended example 5
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD-Memo-UPK-and-CCFAP-family-tuition-Summer-2026-Update.pdf#page=9",
        # Questions 1, 3 and 7
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Understanding-Payments.pdf#page=1",
    )

    def formula(person, period, parameters):
        # The department assigns the family share to the youngest child's
        # certificate first and moves any share left over to the next child.
        # CDD.1050 ranks a registered or licensed provider on a fixed schedule
        # ahead of a relative or a variable schedule, and every certificate
        # modeled here is of that first kind. No source says how much share one
        # certificate takes before the rest moves on. We take it up to the
        # child's rate, the most the state would pay that provider. Children of
        # the same age take the share in the order they are listed. A month with
        # two schedules or two rate tables assigns the share in each part.
        rates = rates_in_parts(person, period, parameters)
        shares = shares_in_parts(person.spm_unit, period, parameters)
        assigned = [
            assign_share(person, period, rate, share)
            for rate, share in zip(rates, shares)
        ]
        return month_average(assigned, period, parameters)
