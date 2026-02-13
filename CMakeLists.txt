cmake_minimum_required(VERSION 3.16)
project(tf2_rs_launch_tests)

find_package(ament_cmake REQUIRED)

if(BUILD_TESTING)
  find_package(launch_testing_ament_cmake REQUIRED)
  add_launch_test(test/test_tf2_rs_lookup.test.py)
  add_launch_test(test/test_tf2_rs_lookup_timeout.test.py)
  add_launch_test(test/test_pointcloud_transform.test.py)
endif()

ament_package()
