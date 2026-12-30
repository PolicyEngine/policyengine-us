from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ism.ssi_in_kind_support_month import (
    SSIInKindSupportMonth,
    _support_periods,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._ssi_parental_deemed_income import (
    ssi_parental_deemed_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse.ssi_spousal_deeming_child_allocations import (
    ssi_spousal_child_allocation_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_countable_income import (
    ssi_countable_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion import (
    ssi_student_earnings,
    ssi_student_exclusion,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._spouse_income_after_support import (
    ineligible_spouse_income_after_support,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_larger,
    _ssi_is_married,
    _ssi_couple_total,
    _ssi_monthly_joint_claim,
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.ma.dta.ssp.ma_maximum_state_supplement import (
    _ma_state_supplement_rate,
)


def _supplement_after_income(maximum_ss, federal_amount, uncapped_ssi):
    # Recover the published cents or the half-cent from averaging two rates.
    # Convert the combined standard once, at the precision of SSI income.
    state_rate = _published_rate(maximum_ss)
    combined_standard = (federal_amount + state_rate).astype(federal_amount.dtype)
    exhaustion = combined_standard - federal_amount
    reduction = max_(0, -uncapped_ssi)
    return where(
        (reduction > 0) & (reduction >= exhaustion),
        0,
        max_(0, maximum_ss - reduction),
    )


def _published_rate(rate):
    # A joint share can include half a cent if the spouses use different rates.
    return np.round(rate.astype(float) * 200) / 200


def _near_exhaustion(maximum_ss, uncapped_ssi):
    return (maximum_ss > 0) & (np.abs(maximum_ss + uncapped_ssi) < 0.01)


def _precise_supplement(maximum_ss, federal_amount, countable_income):
    # Recover the published rates before comparing to the float64 income budget.
    federal_rate = federal_amount.astype(float).round(2)
    state_rate = _published_rate(maximum_ss)
    balance = (federal_rate + state_rate - countable_income).round(10)
    return min_(state_rate, max_(0, balance))


def _cash(amount):
    """Recover cents only if storing them again gives the same input."""
    precise = amount.astype(np.float64)
    cents = np.round(precise, 2)
    return where(cents.astype(amount.dtype) == amount, cents, precise)


def _entered(person, name, period):
    """Core fills omitted rows with zeros. A reported zero is authoritative."""
    simulation = person.simulation
    if not has_input_for_period(simulation, name, period):
        return False
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get("people", {})
    if not rows or person.count % len(rows):
        return True
    default = getattr(simulation, "_ltss_builder_default_period", None) or period
    mask = []
    for row in rows.values():
        entry = (row or {}).get(name)
        if not isinstance(entry, dict):
            entry = {default: entry}
        mask.append(
            any(
                v is not None
                and (
                    to_period(k) == period
                    or (period.unit == YEAR and to_period(k).start == period.start)
                )
                for k, v in entry.items()
            )
        )
    # An array set directly on the simulation supplies all its rows.
    return np.tile(mask, person.count // len(rows)) if any(mask) else True


def _budget_overridden(person, period, parameters):
    # A supplied subtotal can leave default zeros for other households,
    # so the stored SSI balance alone cannot identify exhausted benefits.
    sources = parameters(period.this_year).gov.ssa.ssi.income.sources
    subtotals = (
        "ssi_countable_income",
        "ssi_income_deemed_from_ineligible_spouse",
        "ssi_earned_income_deemed_from_ineligible_spouse",
        "ssi_unearned_income_deemed_from_ineligible_spouse",
        "ssi_unearned_income_deemed_from_ineligible_parent",
        "ssi_blind_or_disabled_working_student_exclusion",
        "ssi_in_kind_support_and_maintenance",
        "ssi_pmv_amount",
        "ssi_ineligible_child_allocation",
    )
    income = ("ssi_earned_income", "ssi_unearned_income")
    monthly = (
        *income,
        *(name + "_monthly" for name in subtotals),
        "ssi_marital_earned_income",
        "ssi_marital_unearned_income",
        "uncapped_ssi",
        "uncapped_ssi_without_spousal_deeming",
        "ssi_child_support_exclusion",
        "ssi_spousal_deeming_child_allocations",
        "child_support_expense",
        "alimony_expense",
        "pre_tax_health_insurance_premiums",
        *sources.earned,
        *sources.unearned,
    )
    return any(
        has_input_for_period(person.simulation, name, period) for name in monthly
    ) or any(
        has_input_for_period(person.simulation, name, period.this_year)
        for name in (*income, *subtotals)
    )


class _MonthlyIncome:
    """Give the SSI relationship and exclusion helpers unrounded monthly amounts."""

    def __init__(self, person, parameters):
        self.person = person
        self.parameters = parameters
        self.values = {}

    def __getattr__(self, name):
        return getattr(self.person, name)

    def override(self, name, month, calculated, annual=None):
        if annual:
            supplied = _entered(self.person, annual, month.this_year)
            if np.any(supplied):
                amount = _cash(self.person(annual, month.this_year))
                calculated = where(supplied, amount / MONTHS_IN_YEAR, calculated)
        supplied = _entered(self.person, name, month)
        if np.any(supplied):
            calculated = where(supplied, _cash(self.person(name, month)), calculated)
        return calculated

    def source(self, name, month):
        # A monthly entry starts with the month's own cents. Annualize only
        # after recovering them, so source totals need just one division.
        annual = _cash(self.person(name, month.this_year))
        supplied = _entered(self.person, name, month)
        if np.any(supplied):
            annual = where(
                supplied, _cash(self.person(name, month)) * MONTHS_IN_YEAR, annual
            )
        return annual

    def income(self, name, month):
        sources = self.parameters(month.this_year).gov.ssa.ssi.income.sources
        earned = name == "ssi_earned_income"
        names = sources.earned if earned else sources.unearned
        total = np.zeros(self.count)
        for source in names:
            amount = self.source(source, month)
            if source == "employment_income" and earned:
                premiums = self.source("pre_tax_health_insurance_premiums", month)
                amount = amount - min_(max_(0, amount), max_(0, premiums))
            total += amount
        return self.override(name, month, total / MONTHS_IN_YEAR, name)

    def __call__(self, name, period):
        key = (name, period)
        if key in self.values:
            return self.values[key]
        if period.unit != MONTH:
            return self.person(name, period)
        if name in ("ssi_earned_income", "ssi_unearned_income"):
            amount = self.income(name, period)
        elif name in (
            "child_support_received",
            "child_support_expense",
            "alimony_expense",
        ):
            amount = self.source(name, period) / MONTHS_IN_YEAR
        elif name == "ssi_shelter_support_value":
            amount = _cash(self.person(name, period))
        elif name == "ssi_student_earned_income":
            amount = self.override(
                name,
                period,
                ssi_student_earnings(
                    self, period, self.parameters, self("ssi_earned_income", period)
                ),
            )
        else:
            return self.person(name, period)
        self.values[key] = amount
        return amount

    def child_support_exclusion(self, month, unearned):
        # Follow ssi_child_support_exclusion (416.1124, 416.1856 and
        # 416.1866). An adult student needs evidence of an absent parent.
        p = self.parameters(month).gov.ssa.ssi.income.exclusions
        age = self("age_in_month", month)
        child = self("is_child", month)
        minor = child & (age < 18)
        first, second = co_resident_parent_indices(self, month)
        first_id = self("parent_1_id", month.this_year)
        second_id = self("parent_2_id", month.this_year)
        student = (
            ~child
            & self("is_full_time_student", month)
            & (age >= 18)
            & (age < p.blind_or_disabled_working_student.age_limit)
            & (first_id != 0)
            & (second_id != 0)
            & (first_id != second_id)
            & ((first < 0) | (second < 0))
        )
        home = self.household.reference_entity.members_entity_id
        head_home = self.tax_unit.max(where(self("is_tax_unit_head", month), home, -1))
        dependent = self("is_tax_unit_dependent", month) & (home == head_home)
        eligible = (
            (minor | student)
            & ((first >= 0) | (second >= 0) | dependent)
            & ~_ssi_is_married(self, month)
            & ~self("is_household_head", month)
        )
        # SI 00830.420 B.3.b counts support paid at home in full.
        other_adult = self.household.sum(~minor) > (~minor).astype(int)
        paid = self.household.sum(
            max_(0, self("child_support_expense", month)) * other_adult
        )
        absent = max_(0, self("child_support_received", month) - paid)
        return eligible * min_(absent * p.child_support_share, max_(0, unearned))

    def set_month(self, name, month, amount):
        annual = name.removesuffix("_monthly") if name.endswith("_monthly") else None
        value = self.override(name, month, amount, annual)
        self.values[name, month] = value
        return value


def _shelter(person, period, parameters, deeming):
    # 416.1140 and 416.1147(c): one actual value for an eligible couple.
    p = parameters(period).gov.ssa.ssi
    applies = person("ssi_pmv_applies", period)
    actual = person("ssi_shelter_support_value", period)
    prior = (
        person("ssi_in_kind_support_month", period.this_year)
        == SSIInKindSupportMonth.SECOND_MONTH_BEFORE
    )
    if np.any(prior):
        for month, selected in _support_periods(person, period, prior):
            actual = where(selected, person("ssi_shelter_support_value", month), actual)
    joint = person("ssi_couple_computation_applies", period)
    fraction = p.income.ism.pmv_fbr_fraction
    general = p.income.exclusions.general

    def shelter_share(rate, share):
        # POMS SI 00835.901 drops fractional cents. Recover whole cents
        # obscured by the stored approximation to one third before flooring.
        cents = np.float64(rate) * share * 100
        return np.floor(np.round(cents, 3)) / 100

    individual = shelter_share(p.amount.individual, fraction) + general
    couple = shelter_share(p.amount.couple, fraction) + general
    # SI 01320.150 B.1.a uses one sixth of the couple rate plus $10.
    deemed = shelter_share(p.amount.couple, fraction / 2) + general / 2
    presumed = where(deeming, deemed, where(joint, couple, individual))
    limit = person.set_month("ssi_pmv_amount_monthly", period, presumed)
    shared = _ssi_couple_larger(person, period, where(applies, actual, 0))
    person.set_month(
        "ssi_in_kind_support_and_maintenance_monthly",
        period,
        applies * where(shared > 0, min_(limit, shared), limit),
    )
    return where(actual > 0, min_(actual, individual), individual)


def _precise_spousal_deeming(person, period, parameters, earned, unearned, allocations):
    def after_support(month):
        return ineligible_spouse_income_after_support(
            person,
            month,
            unearned=person("ssi_unearned_income", month),
            earned=person("ssi_earned_income", month),
            support=person("child_support_expense", month)
            + person("alimony_expense", month),
        )

    spouse = np.maximum(_ssi_spouse_index(person, period), 0)

    def student(month):
        wages = person("ssi_student_earned_income", month)[spouse]
        return person.override(
            "ssi_ineligible_spouse_student_earned_income",
            month,
            min_(wages, after_support(month)[1]),
        )

    spouse_unearned, spouse_earned = after_support(period)
    exclusion = ssi_student_exclusion(person, period, parameters, student, deemor=True)
    spouse_earned = max_(0, spouse_earned - exclusion)
    allocation = person.set_month(
        "ssi_spousal_deeming_child_allocations",
        period,
        ssi_spousal_child_allocation_total(person, period, allocations),
    )
    # Under 20 CFR 416.1163(b), the allocation uses unearned income first.
    deemed_unearned = person.set_month(
        "ssi_unearned_income_deemed_from_ineligible_spouse_monthly",
        period,
        max_(0, spouse_unearned - allocation),
    )
    deemed_earned = person.set_month(
        "ssi_earned_income_deemed_from_ineligible_spouse_monthly",
        period,
        max_(0, spouse_earned - max_(0, allocation - spouse_unearned)),
    )
    earned = max_(
        0,
        earned
        - person("ssi_blind_or_disabled_working_student_exclusion_monthly", period),
    )
    unearned = unearned + person("ssi_in_kind_support_and_maintenance_monthly", period)
    own = _apply_ssi_exclusions_monthly(earned, unearned, parameters, period)
    combined = _apply_ssi_exclusions_monthly(
        earned + deemed_earned, unearned + deemed_unearned, parameters, period
    )
    return person.set_month(
        "ssi_income_deemed_from_ineligible_spouse_monthly",
        period,
        max_(0, combined - own),
    )


def _precise_countable_income(person, period, parameters, deeming_applies):
    person = _MonthlyIncome(person, parameters)
    earned = person("ssi_earned_income", period)
    unearned = person("ssi_unearned_income", period)
    eligible = person(
        "is_ssi_blind_or_disabled_working_student_exclusion_eligible", period.this_year
    )
    student = person.set_month(
        "ssi_blind_or_disabled_working_student_exclusion_monthly",
        period,
        ssi_student_exclusion(
            person,
            period,
            parameters,
            lambda month: where(
                eligible, max_(0, person("ssi_earned_income", month)), 0
            ),
        ),
    )
    support = person.set_month(
        "ssi_child_support_exclusion",
        period,
        person.child_support_exclusion(period, unearned),
    )
    individual_ism = _shelter(person, period, parameters, deeming_applies)
    rates = parameters(period).gov.ssa.ssi.amount
    # 416.1163(b): in Massachusetts the child's own receipt flag controls.
    allocated = person("is_ssi_ineligible_child", period) & ~person(
        "ssi_receives_public_income_maintenance", period.this_year
    )
    excluded = ssi_student_exclusion(
        person,
        period,
        parameters,
        lambda month: person("ssi_student_earned_income", month),
        family_budget=True,
    )
    allocations = person.set_month(
        "ssi_ineligible_child_allocation_monthly",
        period,
        allocated
        * max_(
            0,
            rates.couple
            - rates.individual
            - (max_(0, earned) - excluded + max_(0, unearned)),
        ),
    )
    parent = person.set_month(
        "ssi_unearned_income_deemed_from_ineligible_parent_monthly",
        period,
        ssi_parental_deemed_income(
            person,
            period,
            parameters,
            allocations=allocations,
            earned_income=lambda month: person("ssi_earned_income", month),
            unearned=unearned,
        ),
    )
    spouse = np.maximum(_ssi_spouse_index(person, period.this_year), 0)
    joint = person("ssi_couple_computation_applies", period)
    own = ssi_countable_income(
        person,
        period,
        parameters,
        parent_deemed=parent,
        earned_income=person.override(
            "ssi_marital_earned_income",
            period,
            earned + where(joint, earned[spouse], 0),
        ),
        unearned_income=person.override(
            "ssi_marital_unearned_income",
            period,
            unearned + where(joint, unearned[spouse], 0) - support,
        ),
        spousal_deemed=0,
    )
    deemed = 0
    if deeming_applies.any():
        deemed = where(
            deeming_applies,
            _precise_spousal_deeming(
                person, period, parameters, earned, unearned, allocations
            ),
            0,
        )
    total = person.set_month("ssi_countable_income_monthly", period, own + deemed)
    # 416.1163(e)(2) applies the individual PMV and exclusions afresh.
    cap = _apply_ssi_exclusions_monthly(
        max_(0, earned - student),
        unearned + parent + individual_ism,
        parameters,
        period,
    )
    return total, where(person("ssi_pmv_applies", period), cap, total - deemed)


class ma_state_supplement(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts State Supplement payment amount"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        # PDF pages 4 and 8: 106 CMR 327.120, 327.320 and 327.330.
        "https://www.mass.gov/doc/chapter-327-state-supplement-program-0/download#page=4",
        "https://www.mass.gov/doc/chapter-327-state-supplement-program-0/download#page=8",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1205.htm",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-2025.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320430",
    )

    def formula(person, period, parameters):
        uncapped_ssi = person("uncapped_ssi", period)
        maximum_ss = person("ma_maximum_state_supplement", period)
        federal_amount = person("ssi_amount_if_eligible", period)
        state_supplement = _supplement_after_income(
            maximum_ss, federal_amount, uncapped_ssi
        )

        joint_claim = _ssi_monthly_joint_claim(person, period)
        federal_deeming = person("is_ssi_spousal_deeming_applies_monthly", period)
        deeming_applies = ~joint_claim & federal_deeming
        rebuild = _budget_overridden(person, period, parameters)
        near = (_near_exhaustion(maximum_ss, uncapped_ssi) | rebuild) & ~federal_deeming
        near &= np.logical_not(_entered(person, "uncapped_ssi", period))
        if deeming_applies.any():
            # The ineligible spouse uses the claimant's category for the
            # couple rate. The individual computation caps the deemed payment.
            couple_rate = 2 * _ma_state_supplement_rate(person, period, parameters, "2")
            deemed_rate = max_(maximum_ss, couple_rate.astype(maximum_ss.dtype))
            deemed_ssi = federal_amount - person("ssi_countable_income_monthly", period)
            individual_fbr = parameters(period).gov.ssa.ssi.amount.individual
            individual_amount = ssi_living_arrangement_amount(
                person, period, parameters, individual_fbr
            ).astype(federal_amount.dtype)
            individual_ssi = person("uncapped_ssi_without_spousal_deeming", period)
            near_deemed = deeming_applies & _near_exhaustion(deemed_rate, deemed_ssi)
            near_individual = deeming_applies & _near_exhaustion(
                maximum_ss, individual_ssi
            )
            near_deemed |= deeming_applies & rebuild
            near_individual |= deeming_applies & rebuild
            near_individual &= np.logical_not(
                _entered(person, "uncapped_ssi_without_spousal_deeming", period)
            )
            near |= near_deemed | near_individual

        precise_income = own_income = None
        if near.any():
            precise_income, own_income = _precise_countable_income(
                person, period, parameters, deeming_applies
            )
            state_supplement = where(
                near & ~deeming_applies,
                _precise_supplement(maximum_ss, federal_amount, precise_income),
                state_supplement,
            )

        if deeming_applies.any():
            deemed_supplement = _supplement_after_income(
                deemed_rate, federal_amount, deemed_ssi
            )
            individual_supplement = _supplement_after_income(
                maximum_ss, individual_amount, individual_ssi
            )
            if precise_income is not None:
                deemed_supplement = where(
                    near_deemed,
                    _precise_supplement(deemed_rate, federal_amount, precise_income),
                    deemed_supplement,
                )
                # The federal cap uses a separate individual PMV calculation.
                individual_supplement = where(
                    near_individual,
                    _precise_supplement(maximum_ss, individual_amount, own_income),
                    individual_supplement,
                )
            state_supplement = where(
                deeming_applies,
                min_(deemed_supplement, individual_supplement),
                state_supplement,
            )

        abd = person("is_ssi_aged_blind_disabled", period.this_year)
        meets_resource_test = person("meets_ssi_resource_test", period)
        # 106 CMR 327.120 and 327.320 ask both an individual and a couple to
        # meet SSI's resource test.
        eligible = abd & meets_resource_test
        couple_supplement = _ssi_couple_total(
            person, period.this_year, state_supplement
        )
        payment = where(joint_claim, couple_supplement / 2, state_supplement) * eligible
        minimum_payment = parameters(period).gov.states.ma.dta.ssp.minimum_payment
        return where(payment > 0, max_(payment, minimum_payment), payment)
