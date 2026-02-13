import os
import unittest
import pytest

from launch import LaunchDescription
from launch.actions import ExecuteProcess, RegisterEventHandler, SetEnvironmentVariable, Shutdown
from launch.event_handlers import OnProcessExit

import launch_testing
import launch_testing.actions
import launch_testing.asserts


@pytest.mark.rostest
def generate_test_description():
    set_domain = SetEnvironmentVariable(
        name="ROS_DOMAIN_ID", value=os.environ.get("ROS_DOMAIN_ID", "100")
    )

    # Run the smoke node via CLI so a non-zero exit is "normal" for launch.
    smoke = ExecuteProcess(
        cmd=[
            "ros2", "run", "tf2_rs_smoke_node", "tf2_rs_smoke_lookup",
            "--target", "map",
            "--source", "base_link",
            "--timeout-sec", "1.0",
            "--ros-args", "-r", "__node:=tf2_rs_smoke_lookup_timeout",
        ],
        output="screen",
    )

    shutdown_on_exit = RegisterEventHandler(
        OnProcessExit(
            target_action=smoke,
            on_exit=[Shutdown(reason="smoke finished")],
        )
    )

    return (
        LaunchDescription(
            [
                set_domain,
                smoke,
                shutdown_on_exit,
                launch_testing.actions.ReadyToTest(),
            ]
        ),
        {"smoke": smoke},
    )


class TestTimeout(unittest.TestCase):
    def test_reports_timeout(self, proc_output, proc_info, smoke):
        proc_output.assertWaitFor("TIMEOUT:", process=smoke, timeout=5, stream="stderr")
        proc_info.assertWaitForShutdown(process=smoke, timeout=5)


@launch_testing.post_shutdown_test()
class TestTimeoutAfterShutdown(unittest.TestCase):
    def test_exit_code_is_2(self, proc_info, smoke):
        launch_testing.asserts.assertExitCodes(proc_info, process=smoke, allowable_exit_codes=[2])
