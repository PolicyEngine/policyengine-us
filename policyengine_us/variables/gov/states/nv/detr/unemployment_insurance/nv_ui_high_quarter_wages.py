from policyengine_us.model_api import *


class nv_ui_high_quarter_wages(Variable):
    documentation = """
    Total wages paid by employers in the quarter of the base period with
    the highest wages. NRS 612.340(1) sets the weekly benefit amount from this
    figure and NRS 612.375(1)(d)(1) compares base period wages with it. It
    must be positive and no greater than nv_ui_base_period_wages for the
    person to be monetarily eligible.

    The caller supplies wages for the base period that applies to the claim.
    NRS 612.025(1) uses the first four of the last five completed calendar
    quarters before the benefit year, except that if one quarter of that
    period was used in a previous determination of the person's entitlement
    to benefits, the base period is the four completed calendar quarters
    immediately preceding the benefit year. The model does not choose the
    base period itself, and it does not apply the alternate base period of
    NRS 612.025(2).

    On a claim based on federal civilian or qualifying military service,
    include the federal wages assigned to Nevada, which count as if Nevada law
    covered them (5 U.S.C. §§ 8502(b) and 8521; nv_ui says which military
    amount to enter). Leave out railroad wages (NRS 612.335(1)).

    PolicyEngine cannot derive quarterly wages from annual data, so this is a
    direct input rather than a computed value; populate it through test
    fixtures or a reform. It defaults to zero, so the program is inert in
    microsimulation until supplied.
    """

    value_type = float
    entity = Person
    label = "Nevada UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NV
    reference = (
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec025",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec335",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec340",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec375",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
