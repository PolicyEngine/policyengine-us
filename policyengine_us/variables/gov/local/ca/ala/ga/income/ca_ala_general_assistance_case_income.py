from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.ala.ga._case import (
    case_stands,
    case_total,
    counted_cases,
)
from policyengine_us.tools.own_entries import entered_values, reported
from policyengine_us.variables.gov.local.ca.ala.ga.income.ca_ala_general_assistance_countable_income_person import (
    income_from_sources,
)


class ca_ala_general_assistance_case_income(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    unit = USD
    label = "Alameda County General Assistance countable income of the person's case"
    definition_period = MONTH
    defined_for = "in_ala"
    reference = (
        # GA Regulations 9-4-1.1: the income of both spouses or partners.
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=27",
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=29",
    )

    def formula(person, period, parameters):
        source = "ca_ala_general_assistance_countable_income_person"
        individual = person(source, period)
        supplied = reported(person, source, period)
        # A person entry fills blank rows with zero, even in other homes.
        if np.any(supplied) and not np.all(supplied):
            individual = where(
                supplied, individual, income_from_sources(person, period, parameters)
            )
        income = case_total(person, period, individual.astype(np.float64))
        name = "ca_ala_general_assistance_countable_income"
        unit = person.spm_unit.reference_entity
        entered = unit.project(reported(unit, name, period))
        if not np.any(entered):
            return income
        amount = np.rint(unit.project(unit(name, period)).astype(np.float64) * 100)
        original = income
        income = np.rint(original * 100)
        # The members' own incomes stand if the entry is what the unit's formula
        # adds up from them.
        counts = counted_cases(person, period, income / 100)
        own = person.spm_unit.sum(counts * income)
        unrounded = np.rint(person.spm_unit.sum(counts * original) * 100)
        entered = entered & (own != amount) & (unrounded != amount)
        maximum = (
            person("ca_ala_general_assistance_case_maximum", period).astype(np.float64)
            * 100
        )
        # A varying monthly report can replace an annual wage estimate.
        # Do not reinstate cases excluded by pensions or person-level reports.
        excluded = case_stands(person, period) & ~counts & entered
        restored = np.zeros_like(counts)
        estimated = np.zeros_like(counts)
        if np.any(excluded):
            wages = person("employment_income", period.this_year).astype(np.float64)
            estimate = np.rint(case_total(person, period, wages) * 100 / MONTHS_IN_YEAR)
            estimated = excluded & (estimate == income)
            variable_pay = estimated & ~person.spm_unit.any(supplied)
            if np.any(variable_pay):
                restored = variable_pay & varying_reports(unit, name, period)
                counts = counts | restored

        # A case is settled only when every member reported, including zeros.
        # An excluded wage estimate can be replaced only for a wholly blank case.
        if np.any(supplied):
            complete = counts & (case_total(person, period, ~supplied) == 0)
            blank = estimated & (case_total(person, period, supplied) == 0)
            other = (counts & ~complete) | blank
            use_reports = entered & (amount > own) & person.spm_unit.any(complete)
            other &= use_reports
            if np.any(other):
                balance = amount - person.spm_unit.sum(complete * income)
                proposed = allocate(
                    person,
                    period,
                    other,
                    maximum,
                    person.spm_unit.sum(other * maximum),
                    balance,
                    where(case_total(person, period, blank) > 0, 0, income),
                )
                accept = person.spm_unit.any(other) & ~person.spm_unit.any(
                    other & (proposed >= maximum)
                )
                # Leave rejected units on the ordinary allocation below.
                revised = accept & (case_total(person, period, other) > 0)
                original = where(revised, proposed / 100, original)
                entered = entered & ~accept

        # Keep known income unless sharing the excess would disqualify a
        # payable case. Then split the entire report by case maximum instead.
        total = person.spm_unit.sum(counts * maximum)
        keep = (amount > own) & ~person.spm_unit.any(restored)
        share = allocate(
            person, period, counts, maximum, total, amount, where(keep, income, 0)
        )
        lost = counts & keep & (income < maximum) & (share >= maximum)
        if np.any(lost):
            split = allocate(person, period, counts, maximum, total, amount, 0)
            share = where(person.spm_unit.any(lost), split, share)
        counted = case_total(person, period, counts) > 0
        return where(entered & counted, share / 100, original)


def allocate(person, period, counts, maximum, total, amount, base):
    """Split whole cents once per case, including the same cents on both spouses."""
    remaining = amount - person.spm_unit.sum(counts * base)
    share = base + np.floor(remaining * maximum / max_(total, 1))
    residual = amount - person.spm_unit.sum(counts * share)
    row = np.arange(person.count)
    room = counts & (share + 1 < maximum)
    while np.any(room & (residual > 0)):
        last = room & (row == person.spm_unit.max(where(room, row, -1)))
        penny = last & (residual > 0)
        share = share + case_total(person, period, penny)
        residual = residual - person.spm_unit.sum(penny)
        room = room & ~last
    # Only units with no remaining candidate need the fallback.
    last = counts & (row == person.spm_unit.max(where(counts, row, -1)))
    return share + case_total(person, period, last * residual)


def varying_reports(unit, name, period):
    """Compare only entered months, without calculating another month's aid."""
    reports = [
        entered_values(unit, name, month)
        for month in period.this_year.get_subperiods(MONTH)
    ]
    rows = [values if values is not None else [None] * unit.count for values in reports]
    cents = np.rint(np.asarray(rows, dtype=np.float64) * 100)
    low = np.min(where(np.isnan(cents), np.inf, cents), axis=0)
    high = np.max(where(np.isnan(cents), -np.inf, cents), axis=0)
    missing = np.isnan(cents)
    partial = missing.any(axis=0) & ~missing.all(axis=0)
    return unit.project(partial | (low < high))
