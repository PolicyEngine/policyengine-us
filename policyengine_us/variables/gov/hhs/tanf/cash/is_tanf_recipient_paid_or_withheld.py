from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import has_entry
from policyengine_us.variables.gov.hhs.tanf.cash._payment_decides import (
    _payment_decides,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.ca_calworks_receives_aid import (
    receives_calworks_aid,
)


def dc_grant_withheld(spm_unit, period):
    """Whether D.C. withheld a grant below its minimum in some month of the year."""
    district = spm_unit.household("state_code", period) == StateCode.DC
    withheld = np.zeros_like(district)
    if district.any():
        for month in period.get_subperiods(MONTH):
            withheld = withheld | spm_unit("dc_tanf_payment_withheld", month)
    return district & withheld


class is_tanf_recipient_paid_or_withheld(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Receives TANF cash aid, paid or withheld under a state minimum"
    documentation = (
        'SNAP includes benefits "not paid because they are less than a minimum amount". '
        'Arizona R6-12-705(C) says the unit "remains eligible for CA for all other '
        'purposes". '
        'WIC covers a "member of a family that receives assistance" and Head Start '
        'covers families "eligible for public assistance". California MPP 44-315.5 '
        'says such cases "shall be considered to have received a payment for all '
        'other purposes." New Hampshire He-W 670.03(b)(5) says "No payment shall '
        'be made" below the minimum and cites 45 CFR 233.20(a)(3)(viii), which '
        'deems the individual "a recipient of aid for all other purposes" except '
        "community work experience. Hawaii HAR 17-680-7(e) says "
        '"The family shall be considered a financial assistance recipient for '
        'all other purposes". Ohio also counts grants withheld under '
        "OAC 5101:1-23-40(E). D.C. Code § 4-205.51 keeps a family with a grant below "
        '$10 "eligible for TANF for all other purposes". Every other state goes by '
        "the paid amount."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.2#p-273.2(j)(2)(iv)",
        "https://www.ecfr.gov/current/title-7/section-273.8#p-273.8(e)(17)",
        "https://www.law.cornell.edu/uscode/text/42/1786#d_2_A_ii_II",
        "https://www.law.cornell.edu/uscode/text/42/9840#a_1_B_i",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R6-12-705",
        "https://cdss.ca.gov/ord/entres/getinfo/pdf/12EAS.pdf#page=58",
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/680.pdf#page=6",
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-40",
        "https://www.law.cornell.edu/cfr/text/45/233.20#a_3_viii",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.51",
    )

    def formula(spm_unit, period, parameters):
        # Preserve the paid-amount test for earlier years, except in Arizona, whose
        # minimum starts in July 2010, and in D.C., whose minimum starts in April 1999.
        return (
            (spm_unit("tanf", period) > 0)
            | spm_unit("az_tanf_withheld_aid", period)
            | dc_grant_withheld(spm_unit, period)
        )

    def formula_2021_01_01(spm_unit, period, parameters):
        recipient = spm_unit("tanf", period) > 0
        recipient = recipient | spm_unit("az_tanf_withheld_aid", period)
        recipient = recipient | dc_grant_withheld(spm_unit, period)
        state = spm_unit.household("state_code", period)
        california = state == StateCode.CA
        if california.any():
            recipient = recipient | (
                california & receives_calworks_aid(spm_unit, period, "tanf", parameters)
            )

        hawaii = state == StateCode.HI
        if (
            hawaii.any()
            and not parameters(period).gov.hhs.tanf.abolish_tanf
            and not _payment_decides(
                spm_unit,
                period,
                (),
                parameters,
                {"tanf", "tanf_if_takes_up", "hi_tanf"},
            )
        ):
            modeled = (
                hawaii
                & ~has_entry(spm_unit, "tanf", period, "spm_units")
                & ~has_entry(spm_unit, "tanf_if_takes_up", period, "spm_units")
            )
            for month in period.get_subperiods(MONTH):
                recipient = recipient | (
                    modeled
                    & ~has_entry(spm_unit, "hi_tanf", month, "spm_units")
                    & spm_unit("hi_tanf_payment_withheld", month)
                )

        ohio = state == StateCode.OH
        if ohio.any() and not _payment_decides(
            spm_unit, period, {"tanf", "tanf_if_takes_up"}, parameters, {"oh_owf"}
        ):
            participating = ohio & spm_unit("takes_up_tanf_if_eligible", period)
            for month in period.get_subperiods(MONTH):
                # An entered payment decides its own month. A family's entry for a
                # month stores zero for all the others.
                if not has_input_for_period(spm_unit.simulation, "oh_owf", month):
                    recipient = recipient | (
                        participating & spm_unit("oh_owf_grant_withheld", month)
                    )

        new_hampshire = state == StateCode.NH
        if not new_hampshire.any() or _payment_decides(
            spm_unit, period, {"tanf", "tanf_if_takes_up", "nh_fanf"}, parameters
        ):
            return recipient

        participating = new_hampshire & spm_unit("takes_up_tanf_if_eligible", period)
        for month in period.get_subperiods(MONTH):
            # First effective date of He-W 670.03(b)'s modeled minimum.
            if month.start >= (2021, 12, 17):
                recipient = recipient | (
                    participating
                    & spm_unit("nh_fanf_eligible", month)
                    & (spm_unit("nh_fanf", month) == 0)
                )
        return recipient
