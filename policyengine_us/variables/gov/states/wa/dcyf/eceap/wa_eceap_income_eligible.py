from policyengine_us.model_api import *
from policyengine_us.tools.social_security_inputs import (
    SOCIAL_SECURITY_COMPONENTS,
    holds_dataset_inputs,
)
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.wa.dcyf.eceap._applicant_parents import (
    named_parent_income,
)
from policyengine_us.variables.gov.states.wa.dcyf.eceap.wa_eceap_application_family_income_cents import (
    UNREPORTED_INCOME,
)
from policyengine_us.variables.gov.states.wa.dcyf.eceap.wa_eceap_care_arrangement import (
    WAECEAPCareArrangement,
)
from policyengine_us.variables.gov.states.wa.dcyf.eceap.wa_eceap_family_income import (
    eceap_countable_family_income,
)


def eceap_has_prior_income(person, prior_year, parameters, rules):
    simulation = person.simulation
    p = parameters(prior_year)
    eceap = p.gov.states.wa.dcyf.eceap
    records = np.zeros(person.count, dtype=bool)
    itemized = np.zeros(person.count, dtype=bool)
    if "income_sources" not in eceap:
        return records, records, itemized
    # Look for income records, so prior-year demographics alone do not turn
    # missing income into zero. Include reported components of aggregate sources.
    income_variables = (
        *p.gov.household.market_income_sources,
        *eceap.income_sources,
        "unemployment_compensation",
        "social_security",
        "wa_eceap_child_support_paid",
        "wa_eceap_kinship_care_grant",
    )
    if rules:
        income_variables += ("employment_income_before_lsr",)
    else:
        # Before the program's family rules, use the original public
        # inputs and a single calendar year for the entire simulation.
        income_variables += SOCIAL_SECURITY_COMPONENTS
    # Core fills missing rows with zero. Keep explicit zeros, including
    # wages entered under the public name before labor supply response.
    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    for name in income_variables:
        # The person-level market-income total excludes this household item.
        if name == "debt_relief":
            continue
        income_periods = (
            prior_year.get_subperiods(MONTH) if name == "ssi" else [prior_year]
        )
        for income_period in income_periods:
            if not has_input_for_period(simulation, name, income_period):
                continue
            if not rules:
                records[:] = True
                return records, records, itemized
            group = name == "tanf"
            entity = person.spm_unit if group else person
            nonzero = entity(name, income_period) != 0
            itemized |= nonzero
            records |= nonzero
            rows = situation.get("spm_units" if group else "people", {})
            names = (
                (name, "employment_income")
                if name == "employment_income_before_lsr"
                else (name,)
            )
            entered = [
                any(
                    isinstance(row.get(key), dict)
                    and any(
                        str(date) == str(income_period) and value is not None
                        for date, value in row[key].items()
                    )
                    for key in names
                )
                for row in rows.values()
            ]
            if not rows:
                # An exact-period input belongs to the sole family even
                # when zero. With several restored units a zero may be
                # padding for a missing row. Datasets cover every row.
                records |= (
                    person.spm_unit.reference_entity.count == 1
                    or holds_dataset_inputs(simulation)
                )
            elif group:
                units = person.spm_unit.reference_entity.members_entity_id
                records |= np.asarray(entered)[units % len(entered)]
            elif person.count % len(entered) == 0:
                records |= np.tile(entered, person.count // len(entered))
    if not rules:
        return records, records, itemized

    # Migrated Social Security inputs are hidden from the public holders.
    # An exact-year entry, even zero, selects the year for that row only.
    people = situation.get("people", {})
    railroad = np.zeros(person.count, dtype=bool)
    if people and person.count % len(people) == 0:
        names = set(SOCIAL_SECURITY_COMPONENTS)
        names.update(f"{name}_reported" for name in SOCIAL_SECURITY_COMPONENTS)
        names.add("railroad_benefits")
        for index, row in enumerate(people.values()):
            for name in names.intersection(row):
                if not isinstance(row[name], dict):
                    continue
                for date, amount in row[name].items():
                    if str(date) != str(prior_year) or amount is None:
                        continue
                    target = railroad if name == "railroad_benefits" else records
                    target[index :: len(people)] = True
                    if amount != 0:
                        itemized[index :: len(people)] = True
    else:
        if has_input_for_period(simulation, "railroad_benefits", prior_year):
            railroad |= person("railroad_benefits", prior_year) != 0
            itemized |= railroad
        # The reported holder exposes migrated inputs for their exact
        # periods. A projected value from an earlier year is not an entry.
        for name in SOCIAL_SECURITY_COMPONENTS:
            reported = f"{name}_reported"
            holder = simulation.get_holder(reported)
            if prior_year in holder.get_input_periods(simulation.branch_name):
                nonzero = person(reported, prior_year) != 0
                records |= nonzero
                itemized |= nonzero
    # Only named parents' income includes railroad benefits.
    return records, records | railroad, person.spm_unit.any(itemized)


def eceap_income_and_basis(person, period, parameters, uses_fpg, birth_to_three=False):
    year = period.this_year
    spm_unit = person.spm_unit
    prior_year = year.offset(-1, YEAR)
    # PAO-45(1) permits either the prior calendar year or the 12 months before
    # application. Select whole years separately for each family.
    p = parameters(period).gov.states.wa.dcyf.eceap
    policy = p.income
    rules = (
        policy.foster_child_family_of_one
        if birth_to_three
        else policy.preschool_family_rules_in_effect
    )
    records, named_records, itemized = eceap_has_prior_income(
        person, prior_year, parameters, rules
    )
    prior = spm_unit.any(records)
    applicant_verified = np.zeros(person.count, dtype=bool)
    reported_cents = spm_unit("wa_eceap_application_family_income_cents", period)
    # Verification applies to this application only. Core otherwise carries
    # even a verified zero forward to months without an application entry.
    if rules and has_input_for_period(
        person.simulation, "wa_eceap_applicant_income_cents", period
    ):
        applicant_cents = person("wa_eceap_applicant_income_cents", period)
        applicant_verified = applicant_cents != UNREPORTED_INCOME
        reported_cents = where(applicant_verified, applicant_cents, reported_cents)
    has_exact_income = reported_cents != UNREPORTED_INCOME
    total = "wa_eceap_family_income"
    if has_input_for_period(person.simulation, total, prior_year):
        prior |= spm_unit(total, prior_year) >= 0

    spm_size = spm_unit("spm_unit_size", year)
    size = spm_size
    unrelated = related_foster = family_of_one = np.zeros(person.count, dtype=bool)
    unrelated_children = 0
    if rules:
        care = person("wa_eceap_care_arrangement", period)
        unspecified_care = care == WAECEAPCareArrangement.UNSPECIFIED
        legacy_kinship = unspecified_care & person("wa_eceap_kinship_care", year)
        unrelated_foster = (care == WAECEAPCareArrangement.UNRELATED_FOSTER_CARE) | (
            unspecified_care & ~legacy_kinship & person("is_in_foster_care", period)
        )
        unrelated_kinship = care == WAECEAPCareArrangement.UNRELATED_KINSHIP_CARE
        unrelated = unrelated_foster | unrelated_kinship
        related_foster = care == WAECEAPCareArrangement.RELATED_FOSTER_CARE
        family_of_one = (
            unrelated
            | related_foster
            | (care == WAECEAPCareArrangement.KINSHIP_CARE)
            | legacy_kinship
            | (care == WAECEAPCareArrangement.ADOPTED_FROM_CARE)
        )
        # The ordinary unit first excludes unrelated placements in July 2024.
        if policy.foster_child_family_of_one:
            unrelated_children = spm_unit.sum(unrelated)
        size = where(family_of_one, 1, max_(1, spm_size - unrelated_children))

    income = reported_cents / 100
    verified = np.zeros(person.count, dtype=bool)
    for income_year, selected in ((prior_year, prior), (year, ~prior)):
        if not selected.any():
            continue
        annual = spm_unit(total, income_year)
        supplied = has_input_for_period(person.simulation, total, income_year)
        verified |= selected & supplied & (annual >= 0)
        adjust = (
            selected
            & ~family_of_one
            & ~has_exact_income
            & ~verified
            & (
                (unrelated_children > 0)
                | (income_year != year)
                | supplied
                | (not rules)
            )
        )
        if adjust.any():
            adjusted = eceap_countable_family_income(
                spm_unit,
                person,
                income_year,
                parameters,
                unrelated if policy.foster_child_family_of_one else False,
                year,
                family_rules=rules,
            )
            annual = where(adjust, adjusted, annual)
        income = where(selected & ~has_exact_income, annual, income)

    if rules:
        entered = person("wa_eceap_applicant_family_size", year)
        income_year = prior_year if named_records.any() else year
        named, amount, linked_size, complete, named_prior = named_parent_income(
            person,
            income_year,
            year,
            parameters,
            unrelated,
            related_foster,
            entered,
            named_records,
        )
        # Details can separate a different family within a shared unit,
        # but cannot displace a verified total for the same people.
        use_named = named & ~has_exact_income & (~verified | (itemized & ~complete))
        if income_year == prior_year and (use_named & ~named_prior).any():
            current = named_parent_income(
                person,
                year,
                year,
                parameters,
                unrelated,
                related_foster,
                entered,
                named_records,
            )[1]
            amount = where(named_prior, amount, current)
        income = where(use_named, amount, income)
        use_count = ~family_of_one & (use_named | applicant_verified)
        size = where(use_count & named, linked_size, size)
        size = where(use_count & (entered > 0), entered, size)

        # PAO-44 exceptions supersede even a verified family amount.
        grant = (
            person("wa_eceap_care_grant_cents", period) / 100
            if policy.count_care_grant
            else 0
        )
        income = where(family_of_one, grant, income)
        has_exact_income = has_exact_income | family_of_one

        # PAO-44(2)(b): for an unspecified monthly arrangement and a reported
        # kinship flag, calculate the child's applicable payments. The
        # application month selects the sources. Do not use child-specific
        # income before the family-of-one size rule applies.
        if legacy_kinship.any():
            sources = p.kinship_care_income_sources
            for income_year, selected in ((prior_year, prior), (year, ~prior)):
                if (legacy_kinship & selected).any():
                    kinship_income = (
                        add(person, income_year, sources) if len(sources) else 0
                    )
                    income = where(legacy_kinship & selected, kinship_income, income)
            has_exact_income &= ~legacy_kinship

    if uses_fpg:
        state_group = person.household("state_group_str", year)
        basis = where(
            size == spm_size,
            spm_unit("spm_unit_fpg", year),
            fpg(size, state_group, year, parameters),
        )
    else:
        state = person.household("state_code_str", year)
        basis = smi(size, state, period, parameters)
    return income, basis.astype(np.float64), has_exact_income


def eceap_income_at_or_below(income, threshold, has_exact_income):
    income = np.round(income, 2)
    limit = np.round(threshold, 2)
    # The annual family-income variable uses float32. Compare at the same
    # representable precision for those values. Verified cents and care grants
    # retain their precision when two adjacent cents share a float32 value.
    return where(
        has_exact_income,
        income <= limit,
        income.astype(np.float32) <= limit.astype(np.float32),
    )


class wa_eceap_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Income-eligible for Washington ECEAP under the standard pathway"
    definition_period = MONTH
    defined_for = StateCode.WA
    documentation = (
        "From July 2021 for preschool and July 2024 for children under three, "
        "care rules apply first. Naming one married parent also includes the "
        "resident spouse, on a joint or a separate return, unless the pairing "
        "is inferred from ages alone. Verified applicant "
        "cents use the applicant's family size. Shared cents and annual totals "
        "use the ordinary unit size. Named parents replace shared income only "
        "when family membership is settled and no verified amount applies. "
        "Prior details can separate a named family from a larger unit, but "
        "do not replace a verified total for the same family. A size alone "
        "does not separate a family. "
        "Monthly application income test. Use a verified lookback income if "
        "provided. From those dates, prior calendar year records such as wages "
        "and Social Security select that year for the family. A railroad "
        "annuity also selects that year for a named family. Without a named "
        "parent, the ordinary assessment ignores railroad annuities. Before "
        "those dates, the income year is selected across families. "
        "With one year of data, the application "
        "year's income proxies for the lookback. For a prior-year lookback, "
        "children's Social Security is identified by is_child in the income "
        "year or at application. For somebody who has turned 18 since, supply "
        "the income-year age or is_child; absent an is_child input, an omitted "
        "age defaults to 40. "
        "Report verified income for families with incomplete prior-year "
        "records. Apply the care arrangement in the application month. "
        "Verified income and care grants use exact cents, while calculated "
        "annual income uses float32 precision."
    )
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.505",
        # PDF pages 5-6 and 8.
        "https://lawfilesext.leg.wa.gov/biennium/2023-24/Pdf/Bills/Session%20Laws/House/1945-S.SL.pdf#page=5",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/State-Median-Income-Chart.pdf#page=1",
        # PDF pages 48-49.
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wa.dcyf.eceap
        income, basis, has_exact_income = eceap_income_and_basis(
            person, period, parameters, p.uses_fpg
        )
        if p.uses_fpg:
            # 130% FPL ceiling (not 110%): families below 110% FPL have priority
            # for enrollment under RCW 43.216.505, while families between 110%
            # and 130% FPL are allowed for enrollment if space is available
            # under RCW 43.216.512 (no risk factor required). PolicyEngine does
            # not simulate space allocation, so both pathways are treated as
            # eligible. The 130-200% FPL with-risk-factor band is handled in
            # wa_eceap_risk_factor_eligible.
            # Candidate: us-wa:eceap-2024-25-income-basis
            threshold = basis * p.income.fpg_rate
        else:
            threshold = basis * p.income.smi_rate
        return eceap_income_at_or_below(income, threshold, has_exact_income)
