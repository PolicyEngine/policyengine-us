"""Unused helpers and the cps_2023 special case stay removed.

None of these names had a reader in this package or elsewhere in the
PolicyEngine organisation when they were deleted. ``policyengine_us.model_api``
star-imports ``tools.general``, so every formula module could still have
reached the names there; the module-level checks below cover that route.
"""

import importlib.util

import pytest

REMOVED_MODEL_API_NAMES = (
    "BranchedSimulation",
    "get_stored_variables",
    "PERCENT",
    "variable_alias",
    "get_next_threshold",
)
REMOVED_MODULES = (
    "policyengine_us.tools.branched_simulation",
    "policyengine_us.tools.cloning",
)


@pytest.mark.parametrize("name", REMOVED_MODEL_API_NAMES)
def test_model_api_does_not_export_removed_helper(name):
    import policyengine_us.model_api as model_api
    import policyengine_us.tools.general as general_tools

    assert not hasattr(model_api, name)
    assert not hasattr(general_tools, name)


@pytest.mark.parametrize("module_name", REMOVED_MODULES)
def test_removed_helper_module_does_not_exist(module_name):
    assert importlib.util.find_spec(module_name) is None


def test_microsimulation_has_no_default_dataset_year():
    from policyengine_us import Microsimulation

    assert not hasattr(Microsimulation, "default_dataset_year")


def test_dataset_path_naming_cps_2023_keeps_the_default_input_period(monkeypatch):
    """The dataset's name no longer chooses the year its values are labelled with.

    The constructor stops where it would load the dataset, so no file is read;
    the input period it has chosen by then is the one core would use. The
    removed code set the instance's period before this point. A special case
    added after the dataset is resolved, or one that passes the period to
    core's constructor as an argument, would not be caught here.
    """
    import policyengine_us.system as us_system

    class DatasetLoadReached(Exception):
        pass

    def stop_before_loading(dataset):
        raise DatasetLoadReached(dataset)

    monkeypatch.setattr(us_system, "_resolve_dataset_path", stop_before_loading)
    simulation = us_system.Microsimulation.__new__(us_system.Microsimulation)
    with pytest.raises(DatasetLoadReached):
        simulation.__init__(dataset="/local/datasets/cps_2023.h5")

    assert (
        simulation.default_input_period
        == us_system.Microsimulation.default_input_period
    )
