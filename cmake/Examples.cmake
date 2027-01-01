# Only examples and the minimal benchmark need the ROS build environment.
add_custom_target(example-build
  COMMAND "${CMAKE_COMMAND}" -E env --unset=MAKEFLAGS --unset=MFLAGS PYTHONNOUSERSITE=1
    bash "${ROOT}/cmake/packaging/build-examples.sh" "${ROS_PREFIX}" "${OUT}" "${ROS4D_EXAMPLES}"
  WORKING_DIRECTORY "${ROOT}" VERBATIM)
list(APPEND parts example-build)
