/**
 * @module   app/useRoles
 * @layer    ui
 * @stability stable
 *
 * The role catalogue (GET /api/v2/roles: levels, roles, reason codes, certificates, recommendations), fetched once
 * per page load and shared by the evaluator bar and every review screen (it does not depend on the acting role).
 *
 *   const cat = useRoles()   -> catalogue or null while loading
 */
import { useEffect, useState } from "react";
import { api } from "./api";
import { bootData } from "./boot";

const boot = bootData();
let rolesPromise = boot ? Promise.resolve(boot.roles) : null;

/** Role catalogue, fetched once; null until it arrives. */
export function useRoles() {
  const [cat, setCat] = useState(null);
  useEffect(() => {
    let live = true;
    rolesPromise = rolesPromise || api.get("/api/v2/roles").catch(e => { rolesPromise = null; throw e; });
    rolesPromise.then(c => live && setCat(c)).catch(() => {});
    return () => { live = false; };
  }, []);
  return cat;
}
