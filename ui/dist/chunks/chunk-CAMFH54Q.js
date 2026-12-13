var a=["Critical","Major","Minor","Advisory"],e=Object.fromEntries(a.map((r,t)=>[r,t])),s=r=>r in e?e[r]:9,o=r=>r&&r.grade&&(r.grade.display||r.grade.system)||"Advisory";export{a,s as b,o as c};
