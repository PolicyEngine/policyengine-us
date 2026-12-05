import hashlib
from copy import deepcopy
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from policyengine_core.taxbenefitsystems import TaxBenefitSystem
from policyengine_us.entities import *
from policyengine_us.parameters.gov.irs.uprating import (
    set_irs_uprating_parameter,
)
from policyengine_core.simulations import (
    Simulation as CoreSimulation,
    Microsimulation as CoreMicrosimulation,
    IndividualSim as CoreIndividualSim,
)
from policyengine_us.variables.household.demographic.geographic.state.in_state import (
    create_50_state_variables,
)
from policyengine_us.variables.household.demographic.geographic.state_code import (
    StateCode,
)
from policyengine_us.tools.parameters import (
    EARLIEST_STRUCTURAL_REFORM_YEAR,
    FIRST_MODELED_YEAR,
    backdate_parameters,
)
from policyengine_us.reforms import create_structural_reforms_from_parameters
from policyengine_us.parameters.uprating_extensions import (
    CURRENT_LAW_PAYROLL_CAP_COPIES,
)
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    PRE_RESPONSE_INPUTS,
)
from policyengine_core.parameters.operations.homogenize_parameters import (
    homogenize_parameter_structures,
)
from policyengine_core.parameters.operations.interpolate_parameters import (
    interpolate_parameters,
)
from policyengine_core.parameters.operations.propagate_parameter_metadata import (
    propagate_parameter_metadata,
)
from policyengine_core.parameters.operations.uprate_parameters import (
    uprate_parameters,
)
from .tools.default_uprating import add_default_uprating
from .tools.marital_units import infer_missing_marital_units
from .tools.tob import TobCalculationMixin
from .tools.period_branch import delete_input_values
from .tools.social_security_inputs import (
    install_social_security_input_compatibility,
    migrate_social_security_inputs,
)
from .tools.section_911 import validate_section_911_batch_inputs
from .tools.unemployment_compensation_inputs import install_start_month_validation
from .tools.per_capita_uprating import (
    add_per_capita_parameters_for_parameter_uprating,
    add_per_capita_uprating,
    derived_per_capita_series,
    detached_copy,
    is_national_total_path,
    per_capita_nodes_unchanged,
    remove_per_capita_series,
    restore_child_order,
    restore_per_capita_series,
)
from policyengine_us.data.dataset_schema import (
    _DEFAULT_TIME_PERIOD,
    US_ENTITIES,
    USSingleYearDataset,
    USMultiYearDataset,
)

from typing import Annotated
from spm_calculator.policyengine_adapter import build_policyengine_variables
from policyengine_us.spm import (
    SHARED_TREE_MARK,
    SPMSimulationMixin,
    bind_private_entities,
    clone_spm_system,
    create_spm_provider,
    plain_policy_copy,
)

install_social_security_input_compatibility()
install_start_month_validation()

COUNTRY_DIR = Path(__file__).parent

CURRENT_YEAR = 2026
# Structural-reform checks start here rather than at CURRENT_YEAR, so moving the
# default calculation year does not stop reforms from earlier years applying.
DEFAULT_START_DATE = f"{EARLIEST_STRUCTURAL_REFORM_YEAR}-01-01"

# Certified Microcosm build (primary-source US microdata), pinned by build id.
# Microcosm ships from a Hugging Face *dataset* repo, hence the `hf://datasets/`
# prefix handled in `_resolve_dataset_path`.
DEFAULT_DATASET = "hf://datasets/policyengine/populace-us/populace_us_2024.h5@populace-us-2024-spm-20260909"
# Content hash of the certified build the default URI must resolve to.
#
# A Hugging Face tag is a mutable pointer: re-tagging the repository, or a
# truncated or substituted download, would hand the model another schema-valid
# H5 and change every standalone-country result with no rejection anywhere.
# Only the country's own default is checked - an explicit `dataset=` argument
# names the caller's own artifact and remains the caller's responsibility.
DEFAULT_DATASET_SHA256 = (
    "6496cc4393d4d3c6574f76eca231de5898c803b9067645591fd5c4d3e65aee84"
)


@dataclass(frozen=True, eq=False)
class UnreformedBuild:
    """What a system built without a reform records to derive reform systems.

    It holds no reference to the system, so a copy or clone that carries it
    does not keep the original's parameter tree alive.
    """

    # The registry before the structural reforms and per-state variables.
    variables_before_reforms: dict
    # Copies, taken at the same point, of the variables in that registry that
    # uprate by a national total. ``add_per_capita_uprating`` later points the
    # registry's own objects at the per-capita series in place.
    total_uprated_variables: dict
    # The per-capita series ``add_per_capita_uprating`` added to the tree
    # after that point, and copies, as they stood at that point, of those it
    # replaced when it refreshed them.
    per_capita_series_added: frozenset
    per_capita_series_replaced: dict
    # The order of the children of each node holding a replaced series, at
    # that point: a refresh moves the series to the end of its parent.
    per_capita_parent_child_order: dict
    # The children of those nodes when construction finished.
    per_capita_parent_children: dict
    # The registry when construction finished.
    variables: dict


class CountryTaxBenefitSystem(TaxBenefitSystem):
    """
    The tax-benefit system for the United States.
    This structure is a modification of the -core
    package's base TaxBenefitSystem class.

    Args:
        reform (tuple | None): A tuple of reforms to apply to the system.
        If no reform is applied, the system will be initialized with the
        default tax/benefit parameters.

        start_instant(str: ISO date format YYYY-MM-DD): Optional; The first
        date checked when deciding which structural reforms apply; defaults
        to 2024-01-01. Most structural reforms are checked on January 1 of
        ten consecutive years from this date, and some only on this date, so
        set it when a reform's parameter turns on outside those dates.
    """

    variables_dir = COUNTRY_DIR / "variables"
    _social_security_input_compatibility = True
    auto_carry_over_input_variables = True
    basic_inputs = [
        "state_name",
        "employment_income",
        "age",
    ]
    modelled_policies = COUNTRY_DIR / "programs.yaml"

    def preprocess_situation(self, situation, default_period=None):
        situation = infer_missing_marital_units(situation, default_period, self)
        return _mark_ltss_explicit_marital_separation_inputs(situation, default_period)

    def __init__(
        self,
        reform: tuple | None = None,
        start_instant: Annotated[
            str, "ISO date format YYYY-MM-DD"
        ] = DEFAULT_START_DATE,
        spm: dict | None = None,
    ):
        super().__init__(entities, reform=reform)
        self.spm_forecast_provider = create_spm_provider(spm)
        self.add_variables(*build_policyengine_variables())
        self.load_parameters(COUNTRY_DIR / "parameters")
        self.add_abolition_parameters()
        self.parameters = set_irs_uprating_parameter(self.parameters)
        self.parameters = homogenize_parameter_structures(
            self.parameters, self.variables
        )
        self.parameters = propagate_parameter_metadata(self.parameters)
        self.parameters = interpolate_parameters(self.parameters)
        add_per_capita_parameters_for_parameter_uprating(self.parameters)
        self.parameters = uprate_parameters(self.parameters)
        self.parameters = propagate_parameter_metadata(self.parameters)
        add_default_uprating(self)

        # Backdated before any reform is applied. Backdating copies each
        # parameter's earliest value back to the start of FIRST_MODELED_YEAR,
        # so on a parameter first dated after that it would copy a reform
        # value that starts on or before that first date back to that year,
        # and a reform ending before that date would leave the years between
        # the two undefined.
        self.parameters = backdate_parameters(
            self.parameters, first_instant=f"{FIRST_MODELED_YEAR}-01-01"
        )

        # Preserve the processed current-law path before user reforms can
        # remove/change the payroll cap. Owners' draw can keep this ceiling
        # independently or explicitly select no ceiling; the employer payroll
        # tax response holds employer cost at current-law taxes on it.
        for path, label in CURRENT_LAW_PAYROLL_CAP_COPIES.items():
            copy = self.parameters.gov.irs.payroll.social_security.cap.clone()
            copy.name = path
            copy.metadata.update(label=label, economy=False)
            copy.metadata.pop("uprating", None)
            parent, _, child = path.rpartition(".")
            self.parameters.get_child(parent).add_child(child, copy)

        # Nothing above depends on the reform. A system built without one
        # records its policy as it stands here, before the structural reforms,
        # the per-state variables and the per-capita series, so that a reform
        # system can be derived from it by running only the steps below. An
        # empty reform counts as a reform here, as it does for a simulation,
        # which derives its system whenever its reform is not None.
        if reform is not None:
            self._apply_reforms(reform, start_instant)
            self._unreformed_build = None
            return
        variables_before_reforms = dict(self.variables)
        total_uprated_variables = {
            name: variable.clone()
            for name, variable in variables_before_reforms.items()
            if is_national_total_path(variable.uprating)
        }
        series_before = derived_per_capita_series(self.parameters)
        series_copies = {
            path: detached_copy(series) for path, series in series_before.items()
        }
        child_order_before = {
            parent_path: tuple(self.parameters.get_child(parent_path).children)
            for parent_path in {path.rpartition(".")[0] for path in series_before}
        }
        self._apply_reforms(reform, start_instant)
        series_after = derived_per_capita_series(self.parameters)
        series_replaced = {
            path: series_copies[path]
            for path, series in series_before.items()
            if series_after.get(path) is not series
        }
        self._unreformed_build = UnreformedBuild(
            variables_before_reforms=variables_before_reforms,
            total_uprated_variables=total_uprated_variables,
            per_capita_series_added=frozenset(
                series_after.keys() - series_before.keys()
            ),
            per_capita_series_replaced=series_replaced,
            per_capita_parent_child_order={
                parent_path: child_order_before[parent_path]
                for parent_path in {path.rpartition(".")[0] for path in series_replaced}
            },
            per_capita_parent_children={
                parent_path: frozenset(self.parameters.get_child(parent_path).children)
                for parent_path in {path.rpartition(".")[0] for path in series_replaced}
            },
            variables=dict(self.variables),
        )

    def _apply_reforms(self, reform, start_instant):
        """Apply ``reform`` and the structural reforms to processed policy.

        These are the steps of construction that depend on the reform, so
        ``derive_reform_system`` runs them on a copy of an unreformed system.
        """
        if reform:
            # Applied after the parameter processing pipeline so that values
            # a reform inserts at future dates cannot act as defined values
            # during uprating/interpolation, which would freeze the years
            # between the last legislated value and the reform start at the
            # last legislated nominal value (issue #9075) — and before
            # structural-reform detection, which reads reformed parameter
            # values.
            self.apply_reform_set(reform)
            # Backdates parameters the reform added or replaced, as before.
            # Those it only updated already have a value dated by the start of
            # FIRST_MODELED_YEAR, and ``Parameter.update`` never removes
            # values dated before the period it sets, so they keep it.
            self.parameters = backdate_parameters(
                self.parameters, first_instant=f"{FIRST_MODELED_YEAR}-01-01"
            )

        structural_reform = create_structural_reforms_from_parameters(
            self.parameters, start_instant
        )
        if reform is None:
            reform = ()
        reform = (reform, structural_reform)

        for parameter in self.parameters.get_descendants():
            parameter.modified = False

        if reform is not None:
            self.apply_reform_set(reform)

        self.add_variables(*create_50_state_variables())

        # Last, so reforms to a national total or to the population series
        # reach the per-capita series the variables uprate by.
        add_per_capita_uprating(self)
        self._per_capita_uprating_built = True

    def can_derive_reform_systems(self) -> bool:
        """Whether ``derive_reform_system`` gives what a full rebuild would.

        Only a system built without a reform, and changed in neither its
        variable registry nor its parameters since, holds the policy that
        construction reaches before it applies a reform. A clone drops the
        record of the build (``clone_spm_system``); a shallow copy that still
        reads the same registry objects and tree keeps it, and derives the
        same system. A subclass with its own constructor may build more than
        ``_apply_reforms`` gives a derived system, so it is rebuilt.

        The check sees every change to the variable registry, and every
        parameter change made through ``Parameter.update``, which marks the
        parameter and its ancestors modified; reform dictionaries and most
        ``modify_parameters`` modifiers change parameters that way. It does
        not see changes that mark nothing: nodes added or replaced with
        ``add_child``, ``_replace_child`` or ``merge`` (by a modifier, or by
        ``load_extension`` for an extension's parameters), assignments to
        ``values_list[i].value``, and edits to metadata or to a variable's
        attributes. A reform system derived afterwards includes
        such changes, as every simulation that shares this system's policy
        already does; a full rebuild would not. Detecting them would need a
        comparison of the whole tree on every derivation (measured at 0.7 to
        1.6 s, against about 2.75 s for the derivation). The exception is the
        few nodes derivation itself undoes the per-capita step on: if a series
        the build added or refreshed, or the set of children of a node holding
        a refreshed one, has changed, the system is rebuilt.
        """
        build = self.__dict__.get("_unreformed_build")
        if build is None:
            return False
        if type(self).__init__ is not CountryTaxBenefitSystem.__init__:
            return False
        if self.variables.keys() != build.variables.keys() or any(
            self.variables[name] is not variable
            for name, variable in build.variables.items()
        ):
            return False
        # Derivation removes the per-capita series the build added and
        # restores those it refreshed, so those nodes must be as it left them.
        if not per_capita_nodes_unchanged(
            self.parameters,
            build.per_capita_series_added | build.per_capita_series_replaced.keys(),
            build.per_capita_parent_children,
        ):
            return False
        # Construction leaves every parameter unmodified, and
        # ``Parameter.update`` marks what it changes. A node added after
        # construction has no flag at all: an unmarked change, like those
        # the docstring lists.
        return not any(
            getattr(parameter, "modified", False)
            for parameter in self.parameters.get_descendants()
        )

    def derive_reform_system(
        self,
        reform,
        start_instant: Annotated[
            str, "ISO date format YYYY-MM-DD"
        ] = DEFAULT_START_DATE,
        spm: dict | None = None,
    ) -> "CountryTaxBenefitSystem":
        """The system ``CountryTaxBenefitSystem(reform, start_instant, spm)``
        builds, without loading or processing any parameter or variable file.

        Construction loads about 12,000 parameter files and 12,300 variable
        files and then homogenizes, interpolates, uprates and backdates the
        tree, none of which depends on the reform. So copy this system's
        processed parameters and its variable registry from before the
        structural reforms, and run only the steps that follow
        (``_apply_reforms``): apply the reform, detect the structural reforms
        from the reformed parameters at ``start_instant``, add the per-state
        variables and rebuild the per-capita uprating series.

        Like core's ``Reform(baseline)``, this clones the parameter tree and
        copies the variable dictionary, but the result is a
        ``CountryTaxBenefitSystem``. A core ``Reform`` takes its class
        attributes and methods from ``TaxBenefitSystem`` instead, which drops
        ``auto_carry_over_input_variables`` and this class's ``clone`` and
        ``modify_parameters``.

        Variable objects are shared with this system, as ``share_spm_policy``
        shares them with every ordinary simulation: each core operation a
        reform performs on a variable binds a new object to the name. The
        exceptions are the variables that uprate by a national total, which
        the per-capita step changes in place: those are fresh copies of the
        recorded ones.

        Edits written directly into this system's objects, bypassing the
        methods that mark parameters modified, carry over into the derived
        system (see ``can_derive_reform_systems``).
        """
        if not self.can_derive_reform_systems():
            raise ValueError(
                "Only a system built without a reform, and unchanged since, "
                "can derive reform systems; build CountryTaxBenefitSystem("
                "reform=...) instead."
            )
        derived = plain_policy_copy(self)
        derived._unreformed_build = None
        # A simulation may have bound this system as its own; the derived
        # system is not bound to any simulation yet.
        derived.__dict__.pop("simulation", None)
        # Core's clone copies the root node's attributes, including the mark
        # that another system reads this tree and any tracer a traced request
        # wrote there. A tree loaded from files has no mark (which reads as
        # unshared) and no tracer.
        build = self._unreformed_build
        parameters = self.parameters.clone()
        parameters.__dict__.pop(SHARED_TREE_MARK, None)
        parameters.trace = False
        parameters.tracer = None
        parameters.branch_name = None
        # In the default build, the per-capita step that ends construction is
        # the only step after the recorded point that changes the tree: it
        # adds series and refreshes some that parameter uprating built. Undo
        # both, so a reform sees the series a full rebuild has when it
        # applies the reform.
        for path in build.per_capita_series_added:
            remove_per_capita_series(parameters, path)
        for path, earlier in build.per_capita_series_replaced.items():
            restore_per_capita_series(parameters, path, detached_copy(earlier))
        for parent_path, order in build.per_capita_parent_child_order.items():
            restore_child_order(parameters, parent_path, order)
        derived.parameters = parameters
        derived._parameters_at_instant_cache = {}
        derived.variables = dict(build.variables_before_reforms)
        # Fresh copies each time: the per-capita step points them at the
        # per-capita series in place, and a reform's ``update_variable``
        # inherits the national total from them as it does in a full rebuild.
        derived.variables.update(
            (name, variable.clone())
            for name, variable in build.total_uprated_variables.items()
        )
        bind_private_entities(derived)
        derived.spm_forecast_provider = create_spm_provider(spm)
        derived.modelled_policies = deepcopy(self.modelled_policies)
        derived.variable_module_metadata = dict(self.variable_module_metadata)
        # Construction applies the reform before it builds the per-capita
        # series, so ``modify_parameters`` must not rebuild them midway.
        derived._per_capita_uprating_built = False
        derived._apply_reforms(reform, start_instant)
        return derived

    def modify_parameters(self, modifier_function):
        result = super().modify_parameters(modifier_function)
        # Reforms applied after init (core's Simulation applies the reform
        # once more) must reach the derived per-capita series too.
        if getattr(self, "_per_capita_uprating_built", False):
            add_per_capita_uprating(self)
        return result

    def clone(self):
        return clone_spm_system(self)


system = CountryTaxBenefitSystem()


def _move_inputs_to_pre_response_variables(simulation):
    """Store aggregate inputs on the pre-response variables they derive from."""
    for aggregate, pre_response in PRE_RESPONSE_INPUTS.items():
        holder = simulation.get_holder(aggregate)
        for known_period in holder.get_known_periods():
            array = holder.get_array(known_period)
            simulation.set_input(pre_response, known_period, array)
            delete_input_values(holder, known_period)


def _sync_input_variables(simulation):
    """List the variables that hold inputs after the moves and backfill.

    Core records ``input_variables`` before the pre-response moves and the
    ``state_code`` backfill run, so the recorded list still names the emptied
    aggregates and ``state_code_str`` and omits the variables that now hold
    their values. Branch-based variables such as ``marginal_tax_rate`` delete
    every variable outside this list, so a stale list erases those inputs in
    the branch: a wage-earning parent's TANF then counts no earnings.
    """
    moved = (
        *PRE_RESPONSE_INPUTS,
        *PRE_RESPONSE_INPUTS.values(),
        "state_code_str",
        "state_code",
    )

    def holds_input(variable):
        return len(simulation.get_holder(variable).get_known_periods()) > 0

    input_variables = [
        variable
        for variable in simulation.input_variables
        if variable not in moved or holds_input(variable)
    ]
    simulation.input_variables = input_variables + [
        variable
        for variable in moved
        if variable not in input_variables and holds_input(variable)
    ]


def _rebuild_baseline_branch(simulation):
    """Branch a reformed simulation's baseline again, after the moves.

    Core branches the baseline while it constructs a reformed simulation,
    before the wrappers move inputs and backfill ``state_code``. The branch
    therefore kept ``employment_income`` and ``weekly_hours_worked`` as
    inputs, left ``employment_income_before_lsr`` and
    ``weekly_hours_worked_before_lsr`` empty, and kept the stale
    ``input_variables``. Its TANF counted no earnings, and the baseline
    marginal tax rate that labor supply responses compare against erased
    pre-response wages. Branching again from the simulation, as core's
    ``subsample`` does, gives the baseline the same inputs as the reform.
    """
    baseline = simulation.branches.pop("baseline", None)
    if baseline is None:
        return
    # A branch copies its parent's attributes, and a baseline whose own
    # baseline is set would compute behavioral responses.
    simulation.baseline = None
    rebuilt = simulation.get_branch("baseline")
    rebuilt.trace = simulation.trace
    rebuilt.tracer = simulation.tracer
    rebuilt.tax_benefit_system = baseline.tax_benefit_system
    # Cloning bound holders to reform variables. Restoring policy must also
    # restore those bindings and remove inputs that exist only in the reform.
    rebuilt._rebind_holders()
    rebuilt._isolate_parameter_tracing()
    simulation.baseline = rebuilt


def _backfill_state_code_from_str(simulation):
    """Backfill the ``state_code`` enum from a ``state_code_str`` input.

    The geography variables derive one-directionally
    (``state_fips`` -> ``state_name`` -> ``state_code`` -> ``state_code_str``),
    so a situation that sets only ``state_code_str`` feeds no upstream reader:
    every variable that reads the ``state_code`` enum silently falls back to
    its default (``StateCode.CA``) while ``state_code_str`` readers see the
    intended state (PolicyEngine/policyengine-us#8887).

    Mirror the ``employment_income`` -> ``employment_income_before_lsr`` moves
    above: when ``state_code`` has no known periods but ``state_code_str``
    does, encode the strings into ``state_code`` and drop the
    ``state_code_str`` arrays so derivation is canonical (``state_code_str``
    re-derives from ``state_code``). An explicitly set ``state_code`` always
    wins, and datasets are unaffected because they carry ``state_fips`` rather
    than ``state_code_str``.
    """
    state_code = simulation.get_holder("state_code")
    if state_code.get_known_periods():
        # An explicit state_code (e.g. from a dataset or situation) wins.
        return
    state_code_str = simulation.get_holder("state_code_str")
    for known_period in state_code_str.get_known_periods():
        array = state_code_str.get_array(known_period)
        simulation.set_input("state_code", known_period, StateCode.encode(array))
        state_code_str.delete_arrays(known_period)


def _mark_ltss_explicit_marital_separation_inputs(situation, default_period=None):
    """Mark persons/periods where sparse LTSS inputs (marital_separation,
    monthly_age) were explicitly provided.

    Without explicit-input markers, passing
    ``medicaid_ltss_is_month_of_marital_separation=False`` for one couple pads
    other couples with ``False``, and passing ``monthly_age`` for one person
    pads omitted adults with ``0`` while explicit ``monthly_age=0`` infants
    must not be overwritten by annual ``age``'s default of ``40``.
    """
    if not isinstance(situation, dict):
        return situation
    people = situation.get("people")
    if not isinstance(people, dict):
        return situation
    sparse_pairs = (
        (
            "medicaid_ltss_is_month_of_marital_separation",
            "medicaid_ltss_marital_separation_explicit_marker",
        ),
        (
            "monthly_age",
            "medicaid_ltss_monthly_age_explicit_marker",
        ),
    )
    axes = situation.get("axes")
    active_pairs = []
    for src_var, marker_var in sparse_pairs:
        has_axis = isinstance(axes, (list, tuple)) and any(
            isinstance(ax, dict) and ax.get("name") == src_var
            for dim in axes
            if isinstance(dim, (list, tuple))
            for ax in dim
        )
        has_input = any(
            isinstance(person_data, dict) and src_var in person_data
            for person_data in people.values()
        )
        if has_axis or has_input:
            active_pairs.append((src_var, marker_var, has_axis))
    if not active_pairs:
        return situation
    situation = deepcopy(situation)
    person_keys = list(situation["people"].keys())
    for src_var, marker_var, has_axis in active_pairs:
        for person_data in situation["people"].values():
            if not isinstance(person_data, dict) or src_var not in person_data:
                continue
            raw_val = person_data[src_var]
            if raw_val is None:
                continue
            if isinstance(raw_val, dict):
                non_null_keys = [k for k, v in raw_val.items() if v is not None]
                if not non_null_keys:
                    continue
                marker_map = person_data.get(marker_var)
                if not isinstance(marker_map, dict):
                    marker_map = {}
                    person_data[marker_var] = marker_map
                for pkey in non_null_keys:
                    marker_map[pkey] = True
            elif default_period is not None:
                person_data[marker_var] = {str(default_period): True}
            else:
                person_data[marker_var] = True
        if has_axis:
            import numbers

            for dim in situation["axes"]:
                if not isinstance(dim, (list, tuple)):
                    continue
                for ax in dim:
                    if not isinstance(ax, dict) or ax.get("name") != src_var:
                        continue
                    ax_idx = ax.get("index", 0)
                    if ax_idx is None:
                        ax_idx = 0
                    ax_p = ax.get("period") or default_period
                    if (
                        isinstance(ax_idx, numbers.Integral)
                        and not isinstance(ax_idx, bool)
                        and 0 <= int(ax_idx) < len(person_keys)
                    ):
                        p_data = situation["people"][person_keys[int(ax_idx)]]
                        if isinstance(p_data, dict):
                            if ax_p is not None:
                                marker_map = p_data.get(marker_var)
                                if not isinstance(marker_map, dict):
                                    marker_map = {}
                                    p_data[marker_var] = marker_map
                                marker_map[str(ax_p)] = True
                            else:
                                p_data[marker_var] = True
    return situation


_LTSS_SEP_INVALIDATION_VARS = (
    "medicaid_ltss_va_aid_and_attendance_income",
    "medicaid_ltss_excluded_impairment_related_work_expenses",
    "medicaid_ltss_gross_earned_income",
    "medicaid_ltss_gross_unearned_income",
    "medicaid_ltss_qit_adjusted_earned_income",
    "medicaid_ltss_qit_adjusted_unearned_income",
    "medicaid_ltss_qit_adjusted_needs_based_income",
    "medicaid_ltss_qit_adjusted_income",
    "ia_medicaid_ltss_mait_invalid",
    "ok_medicaid_ltss_income_trust_invalid",
    "co_medicaid_ltss_income_trust_invalid",
    "or_medicaid_ltss_income_trust_invalid",
    "medicaid_ltss_special_income_limit",
    "medicaid_ltss_financial_pathway",
    "medicaid_ltss_assistance_unit_size",
    "medicaid_ltss_individual_countable_income",
    "medicaid_ltss_couple_countable_income",
    "medicaid_ltss_countable_income",
    "is_medicaid_ltss_income_eligible",
    "medicaid_ltss_countable_resources",
    "medicaid_ltss_community_spouse_countable_resources",
    "medicaid_ltss_csra",
    "medicaid_ltss_csra_resource_eligible",
    "medicaid_ltss_home_equity_eligible",
    "medicaid_ltss_mmmna",
    "is_medicaid_ltss_financial_threshold_eligible",
)

from contextvars import ContextVar as _LtssContextVar

_IN_LTSS_INVALIDATION = _LtssContextVar("_in_ltss_invalidation", default=False)


def _invalidate_ltss_sep_dependents(simulation, period=None, exclude_var=None):
    if _IN_LTSS_INVALIDATION.get():
        return
    inv_tok = _IN_LTSS_INVALIDATION.set(True)
    try:
        from policyengine_core import periods as pe_periods

        period_obj = None
        if period is not None:
            try:
                period_obj = pe_periods.period(period)
            except Exception:
                period_obj = period
        branch_name = getattr(simulation, "branch_name", "default")
        get_vis = getattr(simulation, "_get_visible_branch_names", None)
        visible_branches = list(get_vis()) if callable(get_vis) else [branch_name]
        _fast_cache = getattr(simulation, "_fast_cache", None)
        # Clear carried-over and spanning non-input arrays (including annual
        # aggregates and earlier same-year months reading the annual aggregate)
        # on exclude_var itself (e.g., deleting July LTCI or resources). For
        # lifetime (ETERNITY) inputs (e.g., disability before age 65), clear
        # every cached year regardless of the dated mutation period.
        excl_var_obj = (
            simulation.tax_benefit_system.variables.get(exclude_var)
            if exclude_var is not None
            else None
        )
        if (
            period_obj is None
            or getattr(excl_var_obj, "definition_period", None) == pe_periods.ETERNITY
            or getattr(period_obj, "unit", None) == pe_periods.ETERNITY
        ):
            cutoff_start = None
        else:
            cutoff_start = period_obj.this_year.start

        # O(1) fast path for non-LTSS households: if this simulation explicitly
        # recorded false for both LTSS flags (fresh simulations initialize both
        # to False; legacy pickled simulations without these attributes fall
        # through to scan existing holders), skip holder scanning completely.
        if (
            hasattr(simulation, "_ltss_ever_computed")
            and hasattr(simulation, "_ltss_has_any_input")
            and not (simulation._ltss_ever_computed or simulation._ltss_has_any_input)
        ):
            return

        # Only inspect already-instantiated LTSS holders on this simulation
        # (never scan all 8,000+ tax_benefit_system.variables when no LTSS
        # holder has been touched — keeps non-LTSS counterfactuals O(1)).
        ltss_holders = []
        for pop in getattr(simulation, "populations", {}).values():
            holders_map = getattr(pop, "_holders", None)
            if not isinstance(holders_map, dict):
                continue
            for v_name, h_obj in list(holders_map.items()):
                if (
                    "medicaid_ltss" in v_name
                    and v_name != exclude_var
                    and not v_name.endswith("_explicit_marker")
                ):
                    ltss_holders.append((v_name, h_obj))
        has_any_ltss_holder = bool(ltss_holders)
        if not has_any_ltss_holder and (
            exclude_var is None
            or all(
                exclude_var not in (getattr(p, "_holders", None) or {})
                for p in getattr(simulation, "populations", {}).values()
            )
        ):
            return

        def _is_recorded_user_input(h_obj, inp_p, vis_b, storage_name=None):
            var_name = h_obj.variable.name
            sp_fn = getattr(h_obj, "_storage_period", None)
            st_p = sp_fn(inp_p) if callable(sp_fn) else inp_p
            # Use ONLY this simulation/branch's own replay snapshot (copied at
            # get_branch time) so post-branch writes on a live parent never
            # promote a child's older raw disk cache into a replayable input.
            uik = getattr(simulation, "_user_input_keys", None)
            if uik is None or (
                (var_name, vis_b, st_p) not in uik
                and (var_name, vis_b, inp_p) not in uik
            ):
                return False
            stores_ui = getattr(h_obj, "_stores_user_input", None)
            if callable(stores_ui):
                return bool(stores_ui(inp_p, vis_b, storage_name=storage_name))
            return True

        def _is_shadowing_ancestor_disk_input(h_obj, inp_p, vis_b):
            mem = getattr(h_obj, "_memory_storage", None)
            disk = getattr(h_obj, "_disk_storage", None)
            if mem is None and disk is None:
                return False
            if _is_recorded_user_input(
                h_obj, inp_p, vis_b, storage_name="memory"
            ) or _is_recorded_user_input(h_obj, inp_p, vis_b, storage_name="disk"):
                return False
            has_raw_here = any(
                st is not None
                and st.has(inp_p, vis_b)
                and not st.is_derived(inp_p, vis_b)
                for st in (mem, disk)
            )
            if not has_raw_here:
                return False
            try:
                start_i = visible_branches.index(vis_b) + 1
            except ValueError:
                start_i = 0
            return any(
                _is_recorded_user_input(h_obj, inp_p, anc_b, storage_name="disk")
                or _is_recorded_user_input(h_obj, inp_p, anc_b, storage_name="memory")
                for anc_b in visible_branches[start_i:]
            )

        def _get_saved_slot(h_obj, inp_p, vis_b):
            """Return (arr, is_user_input) preferring genuine user inputs over raw caches."""
            if _is_shadowing_ancestor_disk_input(h_obj, inp_p, vis_b):
                return None, False
            get_stored = getattr(h_obj, "get_stored_input", None)
            if _is_recorded_user_input(h_obj, inp_p, vis_b):
                if callable(get_stored):
                    val = get_stored(inp_p, vis_b)
                    if val is not None:
                        return val, True
                for loc, st_obj in (
                    ("memory", getattr(h_obj, "_memory_storage", None)),
                    ("disk", getattr(h_obj, "_disk_storage", None)),
                ):
                    if st_obj is not None and _is_recorded_user_input(
                        h_obj, inp_p, vis_b, storage_name=loc
                    ):
                        val = st_obj.get(inp_p, vis_b)
                        if val is not None:
                            return val, True
            for st_obj in (
                getattr(h_obj, "_memory_storage", None),
                getattr(h_obj, "_disk_storage", None),
            ):
                if (
                    st_obj is not None
                    and st_obj.has(inp_p, vis_b)
                    and not st_obj.is_derived(inp_p, vis_b)
                ):
                    val = st_obj.get(inp_p, vis_b)
                    if val is not None:
                        return val, False
            return None, False

        def _get_all_stored_input_periods(h_obj, vis_b):
            periods = set(h_obj.get_input_periods(branch_name=vis_b))
            for loc, st_obj in (
                ("memory", getattr(h_obj, "_memory_storage", None)),
                ("disk", getattr(h_obj, "_disk_storage", None)),
            ):
                if st_obj is None:
                    continue
                known_bp = getattr(st_obj, "get_known_branch_periods", None)
                if callable(known_bp):
                    cand_ps = [p_s for sb, p_s in known_bp() if sb == vis_b]
                else:
                    cand_ps = list(st_obj.get_known_periods(vis_b))
                for p_s in cand_ps:
                    if p_s in periods:
                        continue
                    if _is_recorded_user_input(h_obj, p_s, vis_b, storage_name=loc):
                        periods.add(p_s)
                    elif st_obj.has(p_s, vis_b) and not st_obj.is_derived(p_s, vis_b):
                        periods.add(p_s)
            return periods

        def _has_shadowing_memory_cache(h_obj, inp_p, vis_b):
            if _is_shadowing_ancestor_disk_input(h_obj, inp_p, vis_b):
                return True
            mem = getattr(h_obj, "_memory_storage", None)
            disk = getattr(h_obj, "_disk_storage", None)
            if mem is None or disk is None:
                return False
            return (
                mem.has(inp_p, vis_b)
                and not mem.is_derived(inp_p, vis_b)
                and not _is_recorded_user_input(
                    h_obj, inp_p, vis_b, storage_name="memory"
                )
                and _is_recorded_user_input(h_obj, inp_p, vis_b, storage_name="disk")
            )

        def _restore_saved_slots(h_obj, saved_slots, vis_b):
            for inp_p, (arr_c, is_ui) in saved_slots.items():
                if is_ui:
                    h_obj.set_input(inp_p, arr_c, branch_name=vis_b)
                else:
                    h_obj.put_in_cache(arr_c, inp_p, branch_name=vis_b, derived=False)

        if (
            exclude_var is not None
            and period_obj is not None
            and exclude_var in simulation.tax_benefit_system.variables
        ):
            self_h = simulation.get_holder(exclude_var)
            if self_h is not None:
                self_inputs = set(self_h.get_input_periods(branch_name=branch_name))
                if isinstance(_fast_cache, dict):
                    for k in [
                        ck
                        for ck in list(_fast_cache.keys())
                        if isinstance(ck, tuple)
                        and len(ck) >= 2
                        and ck[0] == exclude_var
                        and ck[1] not in self_inputs
                        and (cutoff_start is None or ck[1].stop >= cutoff_start)
                    ]:
                        _fast_cache.pop(k, None)
                for vis_branch in visible_branches:
                    vis_self_in = set(self_h.get_input_periods(branch_name=vis_branch))
                    all_self_in = _get_all_stored_input_periods(self_h, vis_branch)
                    self_to_del = [
                        p_k
                        for p_k in list(
                            self_h.get_known_periods(branch_name=vis_branch)
                        )
                        if (
                            p_k not in vis_self_in
                            or _has_shadowing_memory_cache(self_h, p_k, vis_branch)
                        )
                        and (cutoff_start is None or p_k.stop >= cutoff_start)
                    ]
                    if not self_to_del:
                        continue
                    saved_self_in = {}
                    for inp_p in all_self_in:
                        if any(
                            inp_p.start <= td.stop and td.start <= inp_p.stop
                            for td in self_to_del
                        ):
                            arr_c, is_ui = _get_saved_slot(self_h, inp_p, vis_branch)
                            if arr_c is not None:
                                saved_self_in[inp_p] = (arr_c.copy(), is_ui)
                    for kp in self_to_del:
                        self_h.delete_arrays(kp, branch_name=vis_branch)
                    _restore_saved_slots(self_h, saved_self_in, vis_branch)
        if not ltss_holders:
            return
        for dep_var, holder in ltss_holders:
            if holder is None:
                continue
            input_periods = set(holder.get_input_periods(branch_name=branch_name))
            if isinstance(_fast_cache, dict):
                for k in [
                    ck
                    for ck in list(_fast_cache.keys())
                    if isinstance(ck, tuple)
                    and len(ck) >= 2
                    and ck[0] == dep_var
                    and ck[1] not in input_periods
                    and (cutoff_start is None or ck[1].stop >= cutoff_start)
                ]:
                    _fast_cache.pop(k, None)
            for vis_branch in visible_branches:
                vis_inputs = set(holder.get_input_periods(branch_name=vis_branch))
                all_vis_inputs = _get_all_stored_input_periods(holder, vis_branch)
                to_delete = [
                    kp
                    for kp in list(holder.get_known_periods(branch_name=vis_branch))
                    if (
                        kp not in vis_inputs
                        or _has_shadowing_memory_cache(holder, kp, vis_branch)
                    )
                    and (cutoff_start is None or kp.stop >= cutoff_start)
                ]
                if not to_delete:
                    continue
                saved_inputs = {}
                for inp_p in all_vis_inputs:
                    if any(
                        inp_p.start <= td.stop and td.start <= inp_p.stop
                        for td in to_delete
                    ):
                        arr, is_ui = _get_saved_slot(holder, inp_p, vis_branch)
                        if arr is not None:
                            saved_inputs[inp_p] = (arr.copy(), is_ui)
                for td in to_delete:
                    holder.delete_arrays(td, branch_name=vis_branch)
                _restore_saved_slots(holder, saved_inputs, vis_branch)
    finally:
        _IN_LTSS_INVALIDATION.reset(inv_tok)


_LTSS_EXPLICIT_MARKER_MAP = {
    "medicaid_ltss_is_month_of_marital_separation": (
        "medicaid_ltss_marital_separation_explicit_marker"
    ),
    "monthly_age": "medicaid_ltss_monthly_age_explicit_marker",
}


def _sync_ltss_marital_separation_set_input(
    simulation, variable_name, period, value, raw_set_input=None
):
    if _IN_LTSS_INVALIDATION.get():
        return
    if isinstance(variable_name, str) and "medicaid_ltss" in variable_name:
        simulation._ltss_has_any_input = True
    marker_var = (
        _LTSS_EXPLICIT_MARKER_MAP.get(variable_name)
        if isinstance(variable_name, str)
        else None
    )
    if marker_var is not None:
        import numpy as np

        arr = np.asarray(value)
        marker_val = np.ones(arr.shape, dtype=bool) if arr.ndim > 0 else True
        if marker_var in simulation.tax_benefit_system.variables:
            mk_tok = _IN_LTSS_INVALIDATION.set(True)
            try:
                simulation.set_input(marker_var, period, marker_val)
            finally:
                _IN_LTSS_INVALIDATION.reset(mk_tok)
            input_variables = getattr(simulation, "input_variables", None)
            if input_variables is not None:
                added = [
                    vn
                    for vn in (variable_name, marker_var)
                    if vn not in input_variables
                ]
                if added:
                    simulation.input_variables = [*input_variables, *added]
        fc = getattr(simulation, "_fast_cache", None)
        if isinstance(fc, dict):
            for ck in [
                k
                for k in list(fc.keys())
                if isinstance(k, tuple)
                and len(k) >= 2
                and k[0] in (variable_name, marker_var)
            ]:
                fc.pop(ck, None)
        _invalidate_ltss_sep_dependents(simulation, period, exclude_var=variable_name)
    elif isinstance(variable_name, str) and "medicaid_ltss" in variable_name:
        _invalidate_ltss_sep_dependents(simulation, period, exclude_var=variable_name)


def _sync_ltss_marital_separation_delete_arrays(simulation, variable_name, period=None):
    if not isinstance(variable_name, str):
        return
    marker_var = _LTSS_EXPLICIT_MARKER_MAP.get(variable_name)
    if marker_var is None and "medicaid_ltss" not in variable_name:
        return
    from policyengine_core import periods as pe_periods

    if marker_var is not None:
        if marker_var in simulation.tax_benefit_system.variables:
            marker_holder = simulation.get_holder(marker_var)
            if marker_holder is not None:
                get_vis = getattr(simulation, "_get_visible_branch_names", None)
                vis_branches = (
                    list(get_vis())
                    if callable(get_vis)
                    else [getattr(simulation, "branch_name", "default")]
                )
                if period is None:
                    for vis_b in vis_branches:
                        marker_holder.delete_arrays(branch_name=vis_b)
                else:
                    try:
                        p_obj = pe_periods.period(period)
                    except Exception:
                        p_obj = period
                    for vis_b in vis_branches:
                        marker_holder.delete_arrays(p_obj, branch_name=vis_b)
            _fast_cache = getattr(simulation, "_fast_cache", None)
            if isinstance(_fast_cache, dict):
                p_obj = None
                if period is not None:
                    try:
                        p_obj = pe_periods.period(period)
                    except Exception:
                        p_obj = period
                for k in [
                    ck
                    for ck in list(_fast_cache.keys())
                    if isinstance(ck, tuple)
                    and len(ck) >= 2
                    and ck[0] in (variable_name, marker_var)
                    and (
                        p_obj is None
                        or (ck[1].start <= p_obj.stop and p_obj.start <= ck[1].stop)
                    )
                ]:
                    _fast_cache.pop(k, None)
    else:
        _fast_cache = getattr(simulation, "_fast_cache", None)
        if isinstance(_fast_cache, dict):
            p_obj = None
            if period is not None:
                try:
                    p_obj = pe_periods.period(period)
                except Exception:
                    p_obj = period
            for k in [
                ck
                for ck in list(_fast_cache.keys())
                if isinstance(ck, tuple)
                and len(ck) >= 2
                and ck[0] == variable_name
                and (
                    p_obj is None
                    or (ck[1].start <= p_obj.stop and p_obj.start <= ck[1].stop)
                )
            ]:
                _fast_cache.pop(k, None)
    _invalidate_ltss_sep_dependents(simulation, period, exclude_var=variable_name)


class Simulation(TobCalculationMixin, SPMSimulationMixin, CoreSimulation):
    """
    A simulation of the tax-benefit system for the United States,
    defined against the base simulation class in the -core package.

    This simulation is commonly used for household-level impacts, as it
    does not include society-wide microdata.

    Args:
        start_instant(str: ISO date format YYYY-MM-DD): Optional; The first
        date checked when deciding which structural reforms apply; defaults
        to 2024-01-01. Most structural reforms are checked on January 1 of
        ten consecutive years from this date, and some only on this date, so
        set it when a reform's parameter turns on outside those dates.
    """

    default_tax_benefit_system = CountryTaxBenefitSystem
    default_tax_benefit_system_instance = system
    default_role = "member"
    default_calculation_period = CURRENT_YEAR
    default_input_period = CURRENT_YEAR

    def __init__(self, *args, **kwargs):
        self._ltss_ever_computed = False
        self._ltss_has_any_input = False
        start_instant: Annotated[str, "ISO date format YYYY-MM-DD"] = kwargs.pop(
            "start_instant", DEFAULT_START_DATE
        )
        args, kwargs = self._prepare_spm_system(
            args, kwargs, kwargs.pop("spm", None), start_instant
        )
        validate_section_911_batch_inputs(
            kwargs.get("situation"),
            kwargs.get("default_input_period") or self.default_input_period,
        )
        super().__init__(*args, **kwargs)

        reform = create_structural_reforms_from_parameters(
            self.tax_benefit_system.parameters, start_instant
        )
        if reform is not None:
            self.apply_reform(reform)

        migrate_social_security_inputs(self)
        _move_inputs_to_pre_response_variables(self)
        # Geography backfill: state_code_str-only input -> state_code enum.
        _backfill_state_code_from_str(self)
        _sync_input_variables(self)
        _rebuild_baseline_branch(self)


def _download_or_explain(dataset_str, download):
    """Name the unresolved dataset URI instead of re-raising a Hub exception.

    A build id that is not published yet, a renamed repository and an offline
    cache miss all surface from ``huggingface_hub`` as transport-level errors
    that never mention which dataset the model was asked for.
    """
    from huggingface_hub.errors import HfHubHTTPError, LocalEntryNotFoundError

    try:
        return download()
    except (HfHubHTTPError, LocalEntryNotFoundError) as error:
        raise FileNotFoundError(
            f"Could not resolve the dataset {dataset_str!r}: {error}. "
            "Check that the build id in the URI is published, or pass a "
            "dataset= argument that is."
        ) from error


def _resolve_dataset_path(dataset_str):
    """Resolve a dataset string to a local file path, downloading if needed."""
    if dataset_str.startswith("hf://datasets/"):
        # Hugging Face *dataset* repos (e.g. Microcosm). `download_huggingface_dataset`
        # assumes a model repo, so resolve dataset repos directly. URL form:
        # hf://datasets/<owner>/<repo>/<path/to/file>[@<revision>]
        from huggingface_hub import hf_hub_download

        remainder = dataset_str[len("hf://datasets/") :]
        owner, repo, *file_parts = remainder.split("/")
        repo_filename = "/".join(file_parts)
        version = None
        if "@" in repo_filename:
            repo_filename, version = repo_filename.rsplit("@", 1)
        return _download_or_explain(
            dataset_str,
            lambda: hf_hub_download(
                repo_id=f"{owner}/{repo}",
                filename=repo_filename,
                repo_type="dataset",
                revision=version,
            ),
        )
    if "hf://" in dataset_str:
        from policyengine_core.tools.hugging_face import (
            parse_hf_url,
            download_huggingface_dataset,
        )

        owner, repo, filename, version = parse_hf_url(dataset_str)
        return _download_or_explain(
            dataset_str,
            lambda: download_huggingface_dataset(
                repo=f"{owner}/{repo}",
                repo_filename=filename,
                version=version,
            ),
        )
    elif Path(dataset_str).exists():
        return dataset_str
    else:
        raise FileNotFoundError(f"Dataset file not found: {dataset_str}")


def _file_sha256(file_path):
    digest = hashlib.sha256()
    with open(file_path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


@lru_cache(maxsize=None)
def _checked_default_dataset_digest(file_path, size, mtime_ns):
    """Digest the resolved default build once per process.

    The certified build is ~830 MB, so a per-construction digest would add
    about a third of a second to every default `Microsimulation`. Key the
    digest on the resolved path together with its size and modification time,
    so a replaced or re-downloaded cache entry is digested again rather than
    inheriting the previous file's verdict.
    """
    return _file_sha256(file_path)


def _verify_default_dataset(file_path):
    """Reject a default build whose bytes are not the certified ones."""
    stat = Path(file_path).stat()
    actual = _checked_default_dataset_digest(
        str(file_path), stat.st_size, stat.st_mtime_ns
    )
    if actual != DEFAULT_DATASET_SHA256:
        raise ValueError(
            f"The default dataset {DEFAULT_DATASET} resolved to {file_path}, "
            f"whose content is not the certified build: expected sha256 "
            f"{DEFAULT_DATASET_SHA256}, got {actual}. The build id in the "
            "default URI points at different bytes than this model version "
            "was certified against; upgrade policyengine-us, or pass an "
            "explicit dataset= argument to use that artifact deliberately."
        )


def _is_hdfstore_format(file_path):
    """Check if an HDF5 file uses entity-level HDFStore format.

    Entity-level files have top-level keys like 'person', 'household', etc.
    Variable-centric h5py files have variable names as top-level keys.
    """
    import pandas as pd

    entity_names = set(US_ENTITIES)
    try:
        with pd.HDFStore(file_path, mode="r") as store:
            keys = {k.strip("/").split("/")[0] for k in store.keys()}
            return bool(entity_names & keys)
    except (OSError, IOError, KeyError, ValueError):
        return False


class Microsimulation(TobCalculationMixin, SPMSimulationMixin, CoreMicrosimulation):
    """
    A microsimulation of the tax-benefit system for the United States,
    defined against the base microsimulation class in the -core package.

    This simulation contains society-wide representative microdata, and is
    thus suitable for society-level impacts.

    Args:
        start_instant(str: ISO date format YYYY-MM-DD): Optional; The first
        date checked when deciding which structural reforms apply; defaults
        to 2024-01-01. Most structural reforms are checked on January 1 of
        ten consecutive years from this date, and some only on this date, so
        set it when a reform's parameter turns on outside those dates.
        dataset_end_year(int | None): Optional; The final year to create when
        automatically extending an entity-level single-year dataset. Defaults
        to the latest supported economic-assumption year. This option applies
        only to the default dataset, entity-level HDFStore paths, and
        USSingleYearDataset instances.
    """

    default_tax_benefit_system = CountryTaxBenefitSystem
    default_tax_benefit_system_instance = system
    default_dataset = DEFAULT_DATASET
    # Microdata stays in its base year: core labels a dataset without its own
    # year with the default input period, and values are not uprated for it.
    default_dataset_year = _DEFAULT_TIME_PERIOD
    default_role = "member"
    default_calculation_period = _DEFAULT_TIME_PERIOD
    default_input_period = _DEFAULT_TIME_PERIOD

    def __init__(self, *args, **kwargs):
        self._ltss_ever_computed = False
        self._ltss_has_any_input = False
        start_instant: Annotated[str, "ISO date format YYYY-MM-DD"] = kwargs.pop(
            "start_instant", DEFAULT_START_DATE
        )
        dataset_end_year: int | None = kwargs.pop("dataset_end_year", None)
        args, kwargs = self._prepare_spm_system(
            args, kwargs, kwargs.pop("spm", None), start_instant
        )

        dataset = kwargs.get("dataset")
        # Only the build this model version chose for itself is content-checked
        # below; a caller-supplied dataset= is the caller's own artifact.
        uses_country_default = dataset is None
        if dataset is None:
            # Route the class default through the same interception below as an
            # explicit dataset, so an entity-level (HDFStore) default such as
            # Microcosm is loaded via USSingleYearDataset rather than core's
            # variable-centric loader.
            dataset = self.default_dataset
            kwargs["dataset"] = dataset
        if dataset is not None and isinstance(dataset, str) and "cps_2023" in dataset:
            self.default_input_period = 2023

        # Dataset interception for entity-level HDFStore format.
        #
        # USSingleYearDataset and USMultiYearDataset duck-type the
        # policyengine-core Dataset interface (load(), data_format,
        # time_period, name) so that core's build_from_dataset() can
        # consume them.  Long-term, core should natively support
        # entity-level datasets, making this interception unnecessary.
        if dataset is not None and isinstance(dataset, str):
            local_path = _resolve_dataset_path(dataset)
            if uses_country_default and dataset == DEFAULT_DATASET:
                # A subclass may point `default_dataset` elsewhere; only the
                # shipped default is certified by DEFAULT_DATASET_SHA256.
                _verify_default_dataset(local_path)
            if _is_hdfstore_format(local_path):
                from policyengine_us.data.economic_assumptions import (
                    extend_single_year_dataset,
                )

                single = USSingleYearDataset(file_path=local_path)
                multi = extend_single_year_dataset(single, end_year=dataset_end_year)
                kwargs["dataset"] = multi
            elif dataset_end_year is not None:
                raise ValueError(
                    "dataset_end_year applies only to entity-level "
                    "single-year datasets."
                )
        elif isinstance(dataset, USSingleYearDataset):
            from policyengine_us.data.economic_assumptions import (
                extend_single_year_dataset,
            )

            multi = extend_single_year_dataset(dataset, end_year=dataset_end_year)
            kwargs["dataset"] = multi
        elif dataset_end_year is not None:
            raise ValueError(
                "dataset_end_year applies only to entity-level single-year datasets."
            )
        # USMultiYearDataset instances are already extended and pass
        # through to core unchanged.

        super().__init__(*args, **kwargs)

        reform = create_structural_reforms_from_parameters(
            self.tax_benefit_system.parameters, start_instant
        )
        if reform is not None:
            self.apply_reform(reform)

        migrate_social_security_inputs(self)
        _move_inputs_to_pre_response_variables(self)
        # Geography backfill: state_code_str-only input -> state_code enum.
        # Datasets carry state_fips, so this only fires for situations that
        # explicitly supply state_code_str.
        _backfill_state_code_from_str(self)
        _sync_input_variables(self)
        _rebuild_baseline_branch(self)


def _install_ltss_core_delete_hook():
    from functools import wraps
    from policyengine_core.holders import Holder

    orig_put_in_cache = Holder.put_in_cache
    if not getattr(orig_put_in_cache, "_tracks_ltss_sep_computed", False):

        @wraps(orig_put_in_cache)
        def _put_in_cache_tracking_ltss_sep(
            holder, value, period, branch_name="default", derived=False
        ):
            if "medicaid_ltss" in holder.variable.name:
                sim = getattr(holder, "simulation", None)
                if sim is not None:
                    if derived:
                        sim._ltss_ever_computed = True
                    else:
                        sim._ltss_has_any_input = True
            return orig_put_in_cache(
                holder, value, period, branch_name=branch_name, derived=derived
            )

        _put_in_cache_tracking_ltss_sep._tracks_ltss_sep_computed = True
        Holder.put_in_cache = _put_in_cache_tracking_ltss_sep

    orig_holder_set = Holder._set
    if not getattr(orig_holder_set, "_tracks_ltss_sep_computed", False):

        @wraps(orig_holder_set)
        def _holder_set_tracking_ltss_sep(holder, *args, **kwargs):
            if "medicaid_ltss" in holder.variable.name:
                sim = getattr(holder, "simulation", None)
                if sim is not None:
                    derived = kwargs.get("derived", False)
                    if not derived and len(args) >= 4:
                        derived = bool(args[3])
                    if derived:
                        sim._ltss_ever_computed = True
                    else:
                        sim._ltss_has_any_input = True
            return orig_holder_set(holder, *args, **kwargs)

        _holder_set_tracking_ltss_sep._tracks_ltss_sep_computed = True
        Holder._set = _holder_set_tracking_ltss_sep

    orig_get_branch = CoreSimulation.get_branch
    if not getattr(orig_get_branch, "_copies_ltss_sep_flags", False):

        @wraps(orig_get_branch)
        def _get_branch_copying_ltss_sep(self, *args, **kwargs):
            br = orig_get_branch(self, *args, **kwargs)
            if hasattr(self, "_ltss_ever_computed"):
                br._ltss_ever_computed = bool(
                    getattr(br, "_ltss_ever_computed", False)
                    or self._ltss_ever_computed
                )
            if hasattr(self, "_ltss_has_any_input"):
                br._ltss_has_any_input = bool(
                    getattr(br, "_ltss_has_any_input", False)
                    or self._ltss_has_any_input
                )
            return br

        _get_branch_copying_ltss_sep._copies_ltss_sep_flags = True
        CoreSimulation.get_branch = _get_branch_copying_ltss_sep

    orig_set = CoreSimulation.set_input
    if not getattr(orig_set, "_syncs_ltss_marital_sep", False):

        @wraps(orig_set)
        def _set_input_with_ltss_sync(self, variable_name, period, value):
            result = orig_set(self, variable_name, period, value)
            _sync_ltss_marital_separation_set_input(
                self, variable_name, period, value, raw_set_input=orig_set
            )
            return result

        _set_input_with_ltss_sync._syncs_ltss_marital_sep = True
        CoreSimulation.set_input = _set_input_with_ltss_sync

    orig_del = CoreSimulation.delete_arrays
    if not getattr(orig_del, "_invalidates_ltss_dependents", False):

        @wraps(orig_del)
        def _delete_arrays_with_ltss_sync(self, variable, period=None):
            result = orig_del(self, variable, period)
            _sync_ltss_marital_separation_delete_arrays(self, variable, period)
            return result

        _delete_arrays_with_ltss_sync._invalidates_ltss_dependents = True
        CoreSimulation.delete_arrays = _delete_arrays_with_ltss_sync

    orig_calc = CoreSimulation._calculate
    if not getattr(orig_calc, "_resolves_ltss_sparse_marital_sep", False):

        @wraps(orig_calc)
        def _calculate_with_ltss_sparse_marital_sep(self, variable_name, period=None):
            result = orig_calc(self, variable_name, period)
            if (
                variable_name != "medicaid_ltss_is_month_of_marital_separation"
                or period is None
                or str(getattr(period, "unit", "")) != "month"
                or "medicaid_ltss_marital_separation_explicit_marker"
                not in self.tax_benefit_system.variables
            ):
                return result
            var_obj = self.tax_benefit_system.variables.get(variable_name)
            if (
                var_obj is None
                or getattr(var_obj, "is_neutralized", False)
                or getattr(var_obj, "is_deleted", False)
            ):
                return result
            try:
                ab = self.tax_benefit_system.parameters(period).gov.abolitions
                if variable_name in ab and bool(ab[variable_name]):
                    return result
            except Exception:
                pass
            base_var = system.variables.get(variable_name)
            defined_for_mask = None
            if base_var is not None:
                var_end = getattr(var_obj, "end", None)
                if var_end is not None and period.start.date > var_end:
                    import numpy as np

                    def_val = bool(getattr(var_obj, "default_value", False))
                    exp_res = np.full(np.asarray(result).shape, def_val, dtype=bool)
                    exp_res.setflags(write=False)
                    fc = getattr(self, "_fast_cache", None)
                    if isinstance(fc, dict) and (variable_name, period) in fc:
                        fc[(variable_name, period)] = exp_res
                    return exp_res
                if getattr(var_obj, "adds", None) != getattr(
                    base_var, "adds", None
                ) or getattr(var_obj, "subtracts", None) != getattr(
                    base_var, "subtracts", None
                ):
                    return result
                v_fn = var_obj.get_formula(period)
                b_fn = base_var.get_formula(period)
                if v_fn is not b_fn and (
                    v_fn is None
                    or b_fn is None
                    or getattr(v_fn, "__code__", None)
                    != getattr(b_fn, "__code__", None)
                ):
                    return result
            import numpy as np

            bn = getattr(self, "branch_name", "default")
            mk_h = self.get_holder("medicaid_ltss_marital_separation_explicit_marker")
            if mk_h is None or not mk_h.get_input_periods(branch_name=bn):
                return result
            exp_mask = np.asarray(
                self.calculate(
                    "medicaid_ltss_marital_separation_explicit_marker", period
                ),
                dtype=bool,
            )
            if np.all(exp_mask):
                return result
            # Only evaluate `defined_for` when omitted rows actually need fallback.
            defined_for = getattr(var_obj, "defined_for", None)
            if defined_for is not None:
                defined_for_mask = np.asarray(
                    self.calculate(defined_for, period, map_to=var_obj.entity.key) > 0,
                    dtype=bool,
                )
            # Mixed sparse batch: omitted rows default to institutional admission month,
            # applying any active `defined_for` mask to omitted rows while preserving
            # Core's direct-input precedence on explicit rows.
            fallback = np.asarray(
                self.calculate(
                    "medicaid_ltss_is_month_of_institutional_admission", period
                ),
                dtype=bool,
            )
            if defined_for_mask is not None:
                fallback = np.where(
                    defined_for_mask,
                    fallback,
                    bool(getattr(var_obj, "default_value", False)),
                )
            resolved = np.where(exp_mask, np.asarray(result, dtype=bool), fallback)
            resolved.setflags(write=False)
            fc = getattr(self, "_fast_cache", None)
            if isinstance(fc, dict) and (variable_name, period) in fc:
                fc[(variable_name, period)] = resolved
            return resolved

        _calculate_with_ltss_sparse_marital_sep._resolves_ltss_sparse_marital_sep = True
        CoreSimulation._calculate = _calculate_with_ltss_sparse_marital_sep


_install_ltss_core_delete_hook()


class IndividualSim(CoreIndividualSim):  # Deprecated
    tax_benefit_system = CountryTaxBenefitSystem
    entities = {entity.key: entity for entity in entities}
    default_dataset = DEFAULT_DATASET
    default_roles = dict(
        tax_unit="member",
        spm_unit="member",
        household="member",
        family="member",
    )
    required_entities = [
        "tax_unit",
        "spm_unit",
        "household",
        "family",
    ]
