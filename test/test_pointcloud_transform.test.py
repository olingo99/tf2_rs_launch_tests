import os
import unittest
import pytest

from launch import LaunchDescription
from launch.actions import (
    ExecuteProcess,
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
    set_domain = SetEnvironmentVariable(
        name="ROS_DOMAIN_ID", value=os.environ.get("ROS_DOMAIN_ID", "98")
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
        executable="tf2_rs_smoke_pc2",
        name="tf2_rs_smoke_pointcloud_transform",
        output="screen",
        arguments=[
            "--target", "map",
            "--timeout-sec", "8.0",
        ],
    )

    # Publish a single PointCloud2 with one point at (0,0,0) in frame base_link.
    # data = 12 bytes: x,y,z as float32 little-endian => all zeros.
    pc2_msg = (
        "{"
        "header: {frame_id: 'base_link'}, "
        "height: 1, width: 1, "
        "fields: ["
        "  {name: 'x', offset: 0, datatype: 7, count: 1},"
        "  {name: 'y', offset: 4, datatype: 7, count: 1},"
        "  {name: 'z', offset: 8, datatype: 7, count: 1}"
        "], "
        "is_bigendian: false, "
        "point_step: 12, row_step: 12, "
        "data: [0,0,0,0, 0,0,0,0, 0,0,0,0], "
        "is_dense: true"
        "}"
    )

    pc2_pub_once = ExecuteProcess(
        cmd=[
            "ros2", "topic", "pub",
            "--once",
            "/cloud_in",
            "sensor_msgs/msg/PointCloud2",
            pc2_msg,
        ],
        output="screen",
    )

    shutdown_on_exit = RegisterEventHandler(
        OnProcessExit(
            target_action=smoke,
            on_exit=[Shutdown(reason="pointcloud smoke finished")],
        )
    )

    return (
        LaunchDescription(
            [
                set_domain,
                static_tf,

                # Start the smoke node first so it won't miss the one-shot publish.
                TimerAction(period=0.75, actions=[smoke]),

                # Then publish the cloud once.
                TimerAction(period=1.25, actions=[pc2_pub_once]),

                shutdown_on_exit,
                launch_testing.actions.ReadyToTest(),
            ]
        ),
        {"smoke": smoke},
    )



class TestTf2RsLookup(unittest.TestCase):
    def test_smoke_prints_ok_and_correct_point(self, proc_output, proc_info, smoke):
        # Check success line exists
        proc_output.assertWaitFor("OK:", process=smoke, timeout=10, stream="stdout")

        # Check the numeric result (exact formatting as printed by your node)
        proc_output.assertWaitFor(
            "OK: transformed point -> (1.000, 2.000, 3.000) in map",
            process=smoke,
            timeout=10,
            stream="stdout",
        )

        # Ensure the smoke node exits on its own (avoids SIGINT races)
        proc_info.assertWaitForShutdown(process=smoke, timeout=10)

        
@launch_testing.post_shutdown_test()
class TestPointcloudTransformAfterShutdown(unittest.TestCase):
    def test_exit_code_zero(self, proc_info, smoke):
        launch_testing.asserts.assertExitCodes(
            proc_info, process=smoke, allowable_exit_codes=[0]
        )
