// SPDX-License-Identifier: GPL-3.0-or-later
// WIRE_SOURCE is a checkout of wire, WIRE_MODULES the node_modules of its viewer.
export default {
  resolve: { alias: { wire: `${process.env.WIRE_SOURCE}/web/src`, three: `${process.env.WIRE_MODULES}/three` } },
  server: { hmr: false, watch: null },
  test: {}
};
