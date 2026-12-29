"""Tax-benefit systems pinned to earlier parameters (issue #8114).

The NY EITC/CTC formulas recompute the federal EITC/CTC with parameters
pinned to an earlier vintage (pre-ARPA 2020, pre-TCJA 2017). A simulation's
pinned system copies the parameter tree's nodes and borrows the dated values in
them, so it costs a fraction of a second and little memory, and reads what a
full clone reads (see policyengine_us.spm.pin_spm_policy).

The pinned system must be treated as read-only by all callers.
"""

import weakref

from policyengine_core.parameters import Parameter
from policyengine_core.periods import instant

from policyengine_us.spm import pin_spm_policy

# pin name -> the base system, its parameters and variables, and the system
# pinned from them, all held weakly. The branch that reads a pinned system holds
# it, so this cache keeps nothing alive, a finished simulation included.
_PINNED_TBS_CACHE = {}

# Variables without "ctc", "cdcc" or "eitc" in their names that read those
# credits, so a branch that recomputes them under pinned rules must drop these
# too. The residential clean energy credit's limit subtracts the
# non-refundable CTC (26 U.S.C. 25D(c); Form 5695, line 14 worksheet).
CREDIT_DEPENDENT_VARIABLES = ("residential_clean_energy_credit",)

# Variables without "ctc", "cdcc" or "eitc" in their names that the 2020-IRC
# pin changes and the pinned credits read, so the Alabama branch must
# recompute them too. The IRC section 129 exclusion reduces the CDCC's
# section 21(c) dollar limit (Form 2441 Part III, line 28).
IRC_2020_RECOMPUTED_VARIABLES = ("dependent_care_assistance_exclusion",)


def _get_pinned_tbs(base_tbs, pin_name, pin_fn):
    parameters = base_tbs.parameters
    entry = _PINNED_TBS_CACHE.get(pin_name)
    pinned = None if entry is None else entry[3]()
    # A reform changes a system and keeps its identity: it detaches a private
    # tree in place (see policyengine_us.spm.SharedParameterPolicy), or swaps
    # entries in the variable registry.
    if (
        pinned is not None
        and entry[0]() is base_tbs
        and entry[1]() is parameters
        and entry[2] == base_tbs.variables
    ):
        return pinned
    pinned = pin_spm_policy(base_tbs)
    pin_fn(pinned)
    _PINNED_TBS_CACHE[pin_name] = (
        weakref.ref(base_tbs),
        weakref.ref(parameters),
        weakref.WeakValueDictionary(base_tbs.variables),
        weakref.ref(pinned),
    )
    return pinned


def _pin_pre_arpa_eitc(tbs):
    """Apply pre-ARPA EITC rules with 2021 indexing for Alabama and New York."""
    # New York decoupled from changes after March 1, 2020, and Alabama
    # uses the Code as of December 31, 2020. Both retain 2021 indexing.
    # Save the indexed amounts before restoring the 2020 rules. Rev. Proc.
    # 2020-45 §3.07(1) gives the pre-ARPA amounts for taxpayers without children.
    pin_date = instant("2020-01-01")
    start = instant("2021-01-01")
    stop = instant("2021-12-31")
    eitc = tbs.parameters.gov.irs.credits.eitc
    indexed_scales = (eitc.max, eitc.phase_out.start, eitc.phase_out.joint_bonus)
    indexed_2021 = [
        [bracket.amount(start) for bracket in scale.brackets]
        for scale in indexed_scales
    ]
    for param in eitc.get_descendants():
        if isinstance(param, Parameter):
            try:
                value = param(pin_date)
                param.update(start=start, stop=stop, value=value)
            except Exception:
                pass
    for scale, amounts in zip(indexed_scales, indexed_2021):
        for bracket, amount in zip(scale.brackets, amounts):
            bracket.amount.update(start=start, stop=stop, value=amount)
    # These federal amounts stored under New York apply to both states.
    pre_arpa = tbs.parameters.gov.states.ny.tax.income.credits.eitc.pre_arpa
    eitc.max.brackets[0].amount.update(
        start=start, stop=stop, value=pre_arpa.childless_max(start)
    )
    eitc.phase_out.start.brackets[0].amount.update(
        start=start, stop=stop, value=pre_arpa.childless_phase_out_start(start)
    )
    eitc.phase_out.joint_bonus.brackets[0].amount.update(
        start=start, stop=stop, value=pre_arpa.childless_joint_bonus(start)
    )


def _pin_pre_tcja_ctc(tbs):
    # Pin the federal CTC parameters to their 2017 (pre-TCJA) values. NY Tax Law
    # 606(c-1)(1) reads IRC section 24 as it stood before Public Law 115-97 and
    # sets no end date, so the pin has none.
    for ctc_parameter in tbs.parameters.gov.irs.credits.ctc.get_descendants():
        if isinstance(ctc_parameter, Parameter):
            ctc_parameter.update(
                start=instant("2017-01-01"),
                value=ctc_parameter("2017-01-01"),
            )


def _pin_2020_irc(tbs):
    """Apply the December 31, 2020 Code to Alabama's 2021 recomputation."""
    # Alabama Act 2022-37 (HB 231) recomputes the federal Child Tax Credit,
    # Child and Dependent Care Credit, and Earned Income Credit "as if the
    # individual paid the federal income tax that would otherwise have been
    # paid under the provisions of the Internal Revenue Code in effect on
    # December 31, 2020," using the current-year information. This applied only
    # to tax year 2021 (the one-year ARPA expansion); the 2022+ Alabama
    # worksheets are Part I only. IRC §32(j) still indexes the EITC for 2021.
    # The section 21(c) limit is reduced by the amount excludable under
    # section 129, so the 2020-rule CDCC also uses the 2020 section 129 cap:
    # $5,000 ($2,500), not the $10,500 ($5,250) that ARPA section 9632 set for
    # 2021. The worksheet recomputes the credit "based on 2020 Form 2441 Line
    # 11", and line 21 of the 2020 form enters $5,000.
    pin_date = instant("2020-01-01")
    start = instant("2021-01-01")
    stop = instant("2021-12-31")
    credits = tbs.parameters.gov.irs.credits
    dependent_care_assistance = (
        tbs.parameters.gov.irs.gross_income.dependent_care_assistance_programs
    )
    _pin_pre_arpa_eitc(tbs)
    pinned = [
        (param, pin_date)
        for subtree in (credits.ctc, credits.cdcc, dependent_care_assistance)
        for param in subtree.get_descendants()
        if isinstance(param, Parameter)
    ]
    # The worksheet recomputes the credit "using 2021 information", so the
    # federal choice of 2019 earnings, which began in 2020, does not apply: take
    # the value from before it. New York's recomputation keeps the choice (2021
    # Form IT-215 instructions, lines 6 and 8).
    pinned.append((credits.eitc.election_year, instant("2019-01-01")))
    for param, date in pinned:
        try:
            param.update(start=start, stop=stop, value=param(date))
        except Exception:
            pass
    # ARPA added the CDCC to the list of refundable credits in 2021; restore the
    # 2020 membership so the recomputed CDCC is non-refundable (limited by tax).
    try:
        credits.refundable.update(
            start=start, stop=stop, value=credits.refundable(pin_date)
        )
    except Exception:
        pass
    # The 2020 credit limit worksheets (e.g. the CTC & ODC Worksheet, Pub. 972,
    # p.7) subtract the CDCC from tax before every credit but the foreign tax
    # credit, so the recomputed CDCC must reduce each later credit's limit and
    # count among the non-refundable credits. The 2021 lists omit `cdcc` (it
    # was refundable under ARPA). Add `cdcc` after the foreign tax credit in
    # each current 2021 list whose 2020 version had it, rather than pinning
    # the whole 2020 lists, which would drop `new_clean_vehicle_credit` (2021+).
    credit_lists = [credits.non_refundable] + [
        param
        for param in credits.get_descendants()
        if isinstance(param, Parameter) and param.name.endswith(".preceding_credits")
    ]
    for credit_list in credit_lists:
        try:
            members_2021 = list(credit_list(start))
            if "cdcc" in credit_list(pin_date) and "cdcc" not in members_2021:
                position = (
                    members_2021.index("foreign_tax_credit") + 1
                    if "foreign_tax_credit" in members_2021
                    else 0
                )
                members_2021.insert(position, "cdcc")
            credit_list.update(start=start, stop=stop, value=members_2021)
        except Exception:
            pass


def get_pre_arpa_eitc_tbs(base_tbs):
    """Federal pre-ARPA EITC system with the 2021 inflation adjustments."""
    return _get_pinned_tbs(base_tbs, "ny_pre_arpa_eitc", _pin_pre_arpa_eitc)


def get_2020_irc_tbs(base_tbs):
    """Alabama's 2021 system under Act 2022-37, including the indexed EITC."""
    return _get_pinned_tbs(base_tbs, "al_2020_irc", _pin_2020_irc)


def get_pre_tcja_ctc_tbs(base_tbs):
    """Pre-TCJA (2017-pinned) CTC system for the NY Empire State Child Credit."""
    return _get_pinned_tbs(base_tbs, "ny_pre_tcja_ctc", _pin_pre_tcja_ctc)
