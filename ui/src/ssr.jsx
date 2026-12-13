/**
 * @module   ssr
 * @layer    ui
 * @stability stable
 *
 * Build-time server render of the entry screen (run by ui/ssr.mjs, never part of the browser bundle). It renders the same
 * tree the browser builds for a signed-out visit to `/` (`SignedOut` around `SignIn`), from the boot data, so the page the
 * server sends already shows the sample result, its sourced example and the level diagram, and the browser hydrates it
 * in place.
 */
import { renderToString } from "react-dom/server";
import { SignedOut } from "./app/App.jsx";
import SignIn from "./pages/SignIn.jsx";

/** The HTML of the entry screen. */
export const render = () => renderToString(<SignedOut page={<SignIn />} />);
