import os
import unittest
import pytest

from launch import LaunchDescription
from launch.actions import (
    EmitEvent,
    RegisterEventHandler,
    SetEnvironmentVariable,
    Shutdown,
    TimerAction,
)
from launch.event_handlers import OnProcessExit
from launch_ros.actions import Node

import launch_testing
import launch_testing.actions
import launch_testing.asserts


@pytest.mark.rostest
def generate_test_description():
    # Avoid ROS_DOMAIN_ID crosstalk if tests run in parallel
    set_domain = SetEnvironmentVariable(
        name="ROS_DOMAIN_ID", value=os.environ.get("ROS_DOMAIN_ID", "99")
    )

    static_tf = Node(
        package="tf2_ros",
        executable="static_transform_publisher",
        name="static_tf_pub",
        output="screen",
        arguments=[
            "--x", "1.0", "--y", "2.0", "--z", "3.0",
            "--yaw", "0.0", "--pitch", "0.0", "--roll", "0.0",
            "--frame-id", "map",
            "--child-frame-id", "base_link",
        ],
    )

    smoke = Node(
        package="tf2_rs_smoke_node",
        executable="tf2_rs_smoke_lookup",
        name="tf2_rs_smoke_lookup",
        output="screen",
        arguments=[
            "--target", "map",
            "--source", "base_link",
            "--timeout-sec", "5.0",
        ],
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
                static_tf,
                # small delay reduces flakiness: TF publisher starts before lookup
                TimerAction(period=0.5, actions=[smoke]),
                shutdown_on_exit,
                launch_testing.actions.ReadyToTest(),
            ]
        ),
        {"smoke": smoke},
    )

class TestTf2RsLookup(unittest.TestCase):
    def test_smoke_prints_ok(self, proc_output, proc_info, smoke):
        # Wait for the "OK:" line from stdout
        proc_output.assertWaitFor("OK:", process=smoke, timeout=10, stream="stdout")

        # Critical: wait until the process actually terminates on its own,
        # so it doesn't get SIGINT'ed during launch teardown (exit code -2).
        proc_info.assertWaitForShutdown(process=smoke, timeout=10)

@launch_testing.post_shutdown_test()
class TestTf2RsLookupAfterShutdown(unittest.TestCase):
    def test_exit_code_zero(self, proc_info, smoke):
        launch_testing.asserts.assertExitCodes(
            proc_info, process=smoke, allowable_exit_codes=[0]
        )


