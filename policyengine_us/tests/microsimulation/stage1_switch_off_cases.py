"""Switch-off cases for the data-year projection, and the two-tree differential.

With gov.simulation.project_reported_social_security_retirement off, a run
must give main's arrays and exceptions. These cases cross four loaders (a
single-year file the engine extends, a ``USMultiYearDataset``,
policyengine.py's loading order, a household situation) with six policies
(baseline; a COLA reform; a PIA-formula reform the PIA-ratio lever applies
to reported records; a Core reform that requires the PIA-ratio factor to
follow the joint COLA factor; the retirement base abolished; the base
neutralized) and six requests (a calendar year, one month, two years, year
9999, two years from 9999, and two days from December 31, 9999); the
differential adds the year 10000 as an integer, which core takes as a year
whose first day no date can hold, seven requests through
``calculate_divide`` and ``calculate_add``, which can turn the period asked
for into calendar years (a calendar month, a month from its fifteenth day,
two calendar years, a year from July, two months divided, and no years and
minus one year added), and eight calls to Core (an
add by a keyword core does not take, each option method given ``self`` by
keyword, an add given its period twice, a period of a unit core does not
define through each option method and ``calculate``, and ``calculate`` of a
list holding the name). In the household
situation the first
person also stores the public amount and its reported twin for the two
years from 9999, which pays as a final override.
Each loader can add the inputs only the projection reads: the three
data-year inputs, the reweighting marker and a stored projection output.

test_ss_stage1_switch_off.py runs them under a tripwire. Run as a script,
this module runs them without the new inputs and dumps each result, and
then compares two dumps:

    python -P stage1_switch_off_cases.py dump OUT.npz
    python -P stage1_switch_off_cases.py compare BASE.npz HEAD.npz

With ``PYTHONPATH`` set to another tree's checkout, ``dump`` runs that
tree's model; the module imports nothing of its own tree. One more case
runs a system whose parameter tree lacks the switch.
"""

import json
import sys

import numpy as np
import pandas as pd

AGES = [62, 70, 85]
BASE_YEAR = 2024
SCORING_YEAR = 2029
END_YEAR = 2030
GROUP_ENTITIES = ("household", "tax_unit", "spm_unit", "family", "marital_unit")
REQUESTS = (
    str(SCORING_YEAR),
    f"{SCORING_YEAR}-01",
    f"year:{SCORING_YEAR}:2",
    "9999",
    "year:9999:2",
    "day:9999-12-31:2",
)
# Requests through calculate_divide and calculate_add, which can turn the
# period asked for into calendar years: a calendar month, a month from its
# fifteenth day, two calendar years, a year from July, two months divided,
# and no years and minus one year added.
OPTION_REQUESTS = (
    f"calculate_divide {SCORING_YEAR}-07",
    f"calculate_divide month:{SCORING_YEAR}-07-15:1",
    f"calculate_add year:{SCORING_YEAR}:2",
    f"calculate_add year:{SCORING_YEAR}-07:1",
    f"calculate_divide month:{SCORING_YEAR}-07:2",
    f"calculate_add year:{SCORING_YEAR}:0",
    f"calculate_add year:{SCORING_YEAR}:-1",
)


def _week():
    """A period of a unit core does not define."""
    from policyengine_core.periods import Instant, Period

    return Period(("week", Instant((SCORING_YEAR, 1, 1)), 1))


# Core calls, each ``call(simulation, name)``.
CALLS = {
    "calculate_add name=": lambda simulation, name: simulation.calculate_add(
        name=name, period=SCORING_YEAR
    ),
    "calculate_add self=": lambda simulation, name: type(simulation).calculate_add(
        self=simulation, variable_name=name, period=SCORING_YEAR
    ),
    "calculate_divide self=": lambda simulation, name: type(
        simulation
    ).calculate_divide(
        self=simulation, variable_name=name, period=f"{SCORING_YEAR}-07"
    ),
    "calculate_add period twice": lambda simulation, name: simulation.calculate_add(
        name, SCORING_YEAR, period=END_YEAR
    ),
    "calculate_add week": lambda simulation, name: simulation.calculate_add(
        name, _week()
    ),
    "calculate_divide week": lambda simulation, name: simulation.calculate_divide(
        name, _week()
    ),
    "calculate week": lambda simulation, name: simulation.calculate(name, _week()),
    "calculate [name]": lambda simulation, name: simulation.calculate(
        [name], SCORING_YEAR
    ),
}
DIFFERENTIAL_REQUESTS = (*REQUESTS, 10_000, *OPTION_REQUESTS, *CALLS)
TARGETS = (
    "social_security_retirement",
    "social_security_retirement_base",
    "social_security",
)
# Inputs main has no variable for: what main's loader drops.
NEW_PERSON_COLUMNS = {
    "social_security_retirement_data_year": [float(BASE_YEAR)] * len(AGES),
    "social_security_retirement_data_year_reported": [20_000.0] * len(AGES),
    "social_security_retirement_projected": [99.0] * len(AGES),
}
NEW_HOUSEHOLD_COLUMNS = {"projected_year_reweighted": [1.0] * len(AGES)}
NEW_NAMES = (
    *NEW_PERSON_COLUMNS,
    *NEW_HOUSEHOLD_COLUMNS,
    "social_security_retirement_data_year_age",
    "social_security_retirement_projected_from_data_year",
    "social_security_retirement_data_year_pia",
    "social_security_retirement_grown",
    "social_security_retirement_grown_from_data_year",
)
SWITCH = "gov.simulation.project_reported_social_security_retirement"
PUBLIC = {
    "social_security_retirement": [20_000.0, 20_000.0, 20_000.0],
    "social_security_survivors": [0.0, 0.0, 5_000.0],
}


def single_year(year, person_columns, household_columns=None):
    """Three one-person households."""
    from policyengine_us.data import USSingleYearDataset

    ids = list(range(1, len(AGES) + 1))
    return USSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "age": [float(age) for age in AGES],
                **{f"person_{entity}_id": ids for entity in GROUP_ENTITIES},
                **person_columns,
            }
        ),
        household=pd.DataFrame(
            {"household_id": ids, "household_weight": 1.0, **(household_columns or {})}
        ),
        **{
            entity: pd.DataFrame({f"{entity}_id": ids}) for entity in GROUP_ENTITIES[1:]
        },
        time_period=year,
    )


def load_like_policyengine_py(dataset, **kwargs):
    """Load ``dataset`` in the order policyengine.py's US model does from
    version 6.19.0 (``src/policyengine/tax_benefit_models/us/model.py``): a
    simulation built from ``situation={}``, marked as over a dataset, its
    populations built from the person table's group IDs, then each table's
    columns set with ``set_input`` for the dataset's year. Its input
    validation and SPM steps are left out."""
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    from policyengine_us import Microsimulation

    class InputMicrosimulation(Microsimulation):
        default_dataset = None

    year = int(dataset.time_period)
    sim = InputMicrosimulation(situation={}, default_input_period=year, **kwargs)
    sim.is_over_dataset = True
    builder = SimulationBuilder()
    builder.populations = sim.tax_benefit_system.instantiate_entities()
    person = dataset.person
    builder.declare_person_entity("person", person["person_id"].values)
    for entity in GROUP_ENTITIES:
        builder.declare_entity(entity, np.unique(person[f"person_{entity}_id"]))
    for entity in GROUP_ENTITIES:
        builder.join_with_persons(
            builder.populations[entity],
            person[f"person_{entity}_id"].values,
            np.array(["member"] * len(person)),
        )
    sim.build_from_populations(builder.populations)
    for entity in ("person", *GROUP_ENTITIES):
        table = getattr(dataset, entity).set_index(f"{entity}_id", drop=False)
        table = table.loc[sim.populations[entity].ids]
        for column in table.columns:
            if column in sim.tax_benefit_system.variables:
                sim.set_input(column, year, table[column].values)
    return sim


def _columns(new):
    return (
        {**PUBLIC, **(NEW_PERSON_COLUMNS if new else {})},
        NEW_HOUSEHOLD_COLUMNS if new else {},
    )


def _extended(reform, new, system):
    from policyengine_us import Microsimulation

    person, household = _columns(new)
    return Microsimulation(
        dataset=single_year(BASE_YEAR, person, household),
        dataset_end_year=END_YEAR,
        reform=reform,
        **({"tax_benefit_system": system} if system is not None else {}),
    )


def _multi_year(reform, new, system):
    from policyengine_us import Microsimulation
    from policyengine_us.data import USMultiYearDataset

    person, household = _columns(new)
    return Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                single_year(year, person, household)
                for year in range(SCORING_YEAR, END_YEAR + 1)
            ]
        ),
        reform=reform,
        **({"tax_benefit_system": system} if system is not None else {}),
    )


def _policyengine_py(reform, new, system):
    person, household = _columns(new)
    return load_like_policyengine_py(
        single_year(SCORING_YEAR, person, household),
        reform=reform,
        **({"tax_benefit_system": system} if system is not None else {}),
    )


def _situation(reform, new, system):
    from policyengine_us import Simulation

    person, household = _columns(new)
    people = {
        f"p{i}": {
            "age": {SCORING_YEAR: age},
            **{name: {SCORING_YEAR: values[i]} for name, values in person.items()},
        }
        for i, age in enumerate(AGES)
    }
    # A public amount stored beside its reported twin pays as a final
    # override, here for a period that reaches past 9999.
    for name in ("social_security_retirement", "social_security_retirement_reported"):
        people["p0"].setdefault(name, {})["year:9999:2"] = 40_000.0
    households = {
        f"h{i}": {
            "members": [f"p{i}"],
            **{name: {SCORING_YEAR: values[i]} for name, values in household.items()},
        }
        for i in range(len(AGES))
    }
    return Simulation(
        situation={"people": people, "households": households},
        reform=reform,
        **({"tax_benefit_system": system} if system is not None else {}),
    )


LOADERS = {
    "extended": _extended,
    "multi_year": _multi_year,
    "policyengine_py": _policyengine_py,
    "situation": _situation,
}


def _dict_reform(parameters):
    from policyengine_core.reforms import Reform

    return Reform.from_dict(parameters, country_id="us")


def _ordered_reform():
    """r7-42's case: a reform that requires the PIA-ratio factor to follow the
    joint COLA factor, as the benefit levers read them."""
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    class social_security_retirement_pia_ratio_factor(Variable):
        requires_computation_after = "social_security_retirement_joint_cola_factor"

    class ordered(Reform):
        def apply(self):
            self.update_variable(social_security_retirement_pia_ratio_factor)

    return ordered


def _neutralized_reform():
    from policyengine_core.reforms import Reform

    class neutralized(Reform):
        def apply(self):
            self.neutralize_variable("social_security_retirement_base")

    return neutralized


FROM_2025 = "2025-01-01.2100-12-31"
POLICIES = {
    "baseline": lambda: None,
    "cola": lambda: _dict_reform(
        {
            "gov.contrib.ssa.benefit_levers.cola.pp_change": {FROM_2025: 0.01},
            "gov.contrib.ssa.benefit_levers.cola.start_year": {FROM_2025: 2026},
        }
    ),
    "pia_formula": lambda: _dict_reform(
        {
            "gov.contrib.ssa.pia.in_effect": {FROM_2025: True},
            "gov.contrib.ssa.pia.factors.first": {FROM_2025: 0.95},
            "gov.contrib.ssa.benefit_levers.pia_ratio.claiming_scenario": {
                FROM_2025: ["age_65"]
            },
        }
    ),
    "ordered": _ordered_reform,
    "base_abolished": lambda: _dict_reform(
        {"gov.abolitions.social_security_retirement_base": {FROM_2025: True}}
    ),
    "base_neutralized": _neutralized_reform,
}


def run_case(loader, policy, *, new, names, system=None, requests=REQUESTS):
    """Each name for each request, in a fixed order: an array, or the
    exception's type and message."""
    import gc

    simulation = LOADERS[loader](POLICIES[policy](), new, system)
    results = {}
    try:
        for request in requests:
            call = CALLS.get(request) if isinstance(request, str) else None
            method, period = "calculate", request
            if call is None and isinstance(request, str) and " " in request:
                method, period = request.split(" ", 1)
            for name in names:
                try:
                    if call is None:
                        values = getattr(simulation, method)(name, period)
                    else:
                        values = call(simulation, name)
                    results[(request, name)] = np.asarray(values)
                except Exception as error:
                    results[(request, name)] = (type(error).__name__, str(error))
    finally:
        del simulation
        gc.collect()
    return results


def _dumped_names(system):
    """Every Social Security variable both trees define, and
    household_net_income."""
    return sorted(
        name
        for name in system.variables
        if name.startswith("social_security") and name not in NEW_NAMES
    ) + ["household_net_income"]


def _switchless_system():
    """A full system whose parameter tree lacks the switch, as main's does."""
    from policyengine_us.system import CountryTaxBenefitSystem

    system = CountryTaxBenefitSystem()
    node = system.parameters.gov.simulation
    if "project_reported_social_security_retirement" in node.children:
        del node.children["project_reported_social_security_retirement"]
        delattr(node, "project_reported_social_security_retirement")
    system._parameters_at_instant_cache = {}
    return system


def dump(path):
    import policyengine_us
    from policyengine_us.system import system

    names = _dumped_names(system)
    arrays, errors = {}, {}
    cases = [(loader, policy, None) for loader in LOADERS for policy in POLICIES]
    cases.append(("extended", "baseline", "switchless"))
    for loader, policy, variant in cases:
        tree = _switchless_system() if variant else None
        results = run_case(
            loader,
            policy,
            new=False,
            names=names,
            system=tree,
            requests=DIFFERENTIAL_REQUESTS,
        )
        for (request, name), value in results.items():
            key = "|".join((loader, policy, variant or "full", str(request), name))
            if isinstance(value, tuple):
                errors[key] = value
            else:
                # Decoded enums are object arrays, which np.load refuses
                # without pickle; their names compare as text.
                arrays[key] = value.astype(str) if value.dtype == object else value
    meta = {
        "tree": policyengine_us.__file__,
        "cases": len(cases),
        "keys": len(arrays) + len(errors),
        "errors": errors,
    }
    np.savez_compressed(path, __meta__=np.array(json.dumps(meta)), **arrays)
    print(json.dumps({k: v for k, v in meta.items() if k != "errors"}))


def compare(base_path, head_path):
    """Equal when every key is in both dumps, every array is equal (NaN
    positions included) and every exception has the same type and message."""
    base, head = np.load(base_path), np.load(head_path)
    base_meta = json.loads(str(base["__meta__"]))
    head_meta = json.loads(str(head["__meta__"]))
    roots = [
        meta["tree"].rsplit("/policyengine_us/", 1)[0]
        for meta in (base_meta, head_meta)
    ]

    def message(error, root):
        return [error[0], error[1].replace(root, "<tree>")]

    problems = []
    base_keys = set(base.files) | set(base_meta["errors"])
    head_keys = set(head.files) | set(head_meta["errors"])
    for key in sorted(base_keys ^ head_keys):
        problems.append(f"only in {'base' if key in base_keys else 'head'}: {key}")
    for key in sorted(base_keys & head_keys - {"__meta__"}):
        in_base, in_head = key in base_meta["errors"], key in head_meta["errors"]
        if in_base or in_head:
            if not (in_base and in_head) or message(
                base_meta["errors"][key], roots[0]
            ) != message(head_meta["errors"][key], roots[1]):
                problems.append(f"exception differs: {key}")
            continue
        a, b = base[key], head[key]
        equal_nan = a.dtype.kind == "f" and b.dtype.kind == "f"
        if a.dtype != b.dtype or not np.array_equal(a, b, equal_nan=equal_nan):
            problems.append(f"array differs: {key}")
    print(
        json.dumps(
            {
                "base_cases": base_meta["cases"],
                "head_cases": head_meta["cases"],
                "keys": len(base_keys & head_keys) - 1,
                "errors": len(base_meta["errors"]),
                "problems": problems[:50],
                "problem_count": len(problems),
            },
            indent=1,
        )
    )
    return not problems


if __name__ == "__main__":
    command, *paths = sys.argv[1:]
    if command == "dump":
        dump(*paths)
    elif command == "compare":
        sys.exit(0 if compare(*paths) else 1)
    else:
        raise SystemExit(f"unknown command {command}")
