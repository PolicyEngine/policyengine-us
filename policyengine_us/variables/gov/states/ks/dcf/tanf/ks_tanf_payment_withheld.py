from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ks.dcf.tanf.ks_tanf import (
    ks_tanf_grant_before_minimum,
    minimum_for_month,
)


def family_receives_tanf(spm_unit, period):
    """WIC and Head Start count a family certified for aid below the minimum."""
    paid_or_withheld = spm_unit("is_tanf_recipient_paid_or_withheld", period.this_year)
    if period.unit == YEAR:
        return paid_or_withheld | any_month(
            spm_unit, period, ["ks_tanf_payment_withheld"]
        )
    return paid_or_withheld | spm_unit("ks_tanf_payment_withheld", period)


class ks_tanf_withheld_snap_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Kansas SNAP members covered by withheld TANF or SSI"
    definition_period = MONTH
    defined_for = StateCode.KS
    reference = (
        "https://content.dcf.ks.gov/ees/keesm/current/keesm2510.htm#2510",
        "https://www.ecfr.gov/current/title-7/section-273.2#p-273.2(j)(2)(i)",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        covered = (
            person("ks_tanf_is_monthly_assistance_unit_member", period)
            | (person("ssi", period) > 0)
            | person("receives_ssi", period)
            # KEESM 2143.4 excludes these people from non-financial tests.
            | person("is_snap_excluded_member", period)
        )
        return spm_unit("ks_tanf_payment_withheld", period) & spm_unit.all(covered)


class ks_tanf_payment_withheld(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Kansas TANF recipient whose payment is withheld"
    documentation = (
        "Whether the unit is eligible for Kansas TANF and takes it up, but gets "
        "no cash because its grant is below the minimum payment. The unit is "
        "still a TANF recipient for programs that ask about participation."
    )
    definition_period = MONTH
    defined_for = "ks_tanf_eligible"
    reference = (
        # K.A.R. 30-4-140(a)(2): "recipient status shall continue"
        "https://www.sos.ks.gov/publications/KAR/2022/2022_KAR_Volumes_Book_3.pdf#page=40",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm2510.htm#2510",
    )

    def formula(spm_unit, period, parameters):
        # Read the calculated grant, not ks_tanf, which is also $0 when it is
        # entered as $0 or abolished. An eligible unit whose grant rounds down
        # to $0 gets no payment either.
        grant = ks_tanf_grant_before_minimum(spm_unit, period, parameters)
        minimum_payment = minimum_for_month(spm_unit, period, parameters)
        takes_up = spm_unit("takes_up_tanf_if_eligible", period.this_year)
        gov = parameters(period).gov
        switches = getattr(gov, "abolitions", None)
        abolished = gov.hhs.tanf.abolish_tanf or (
            switches is not None
            and any(
                name in switches and bool(switches[name])
                for name in ("ks_tanf", "tanf", "tanf_if_takes_up")
            )
        )
        return takes_up & ((grant < minimum_payment) | (grant == 0)) & (not abolished)
