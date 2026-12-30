# Component packaging stages files under <component>/usr. The login shell
# reads /etc/profile.d, so move just this file inside the DEB staging area.
if(CPACK_GENERATOR STREQUAL "DEB")
  set(stage "${CPACK_TEMPORARY_DIRECTORY}/runtime")
  file(MAKE_DIRECTORY "${stage}/etc/profile.d")
  file(RENAME "${stage}/usr/etc/profile.d/ros4d.sh" "${stage}/etc/profile.d/ros4d.sh")
endif()
