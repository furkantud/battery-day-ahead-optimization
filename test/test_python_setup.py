import pyomo.environ as pyo

# Small test model to check that Pyomo and the HiGHS solver are installed correctly.
# Expected output: 10.0 and 1.0
m = pyo.ConcreteModel()

m.x = pyo.Var(bounds=(0, 10))
m.u = pyo.Var(domain=pyo.Binary)

m.min_load = pyo.Constraint(expr=m.x >= 3 * m.u)
m.max_load = pyo.Constraint(expr=m.x <= 10 * m.u)

m.obj = pyo.Objective(expr=5 * m.u - 2 * m.x, sense=pyo.minimize)

solver = pyo.SolverFactory("appsi_highs")
solver.solve(m)

print(pyo.value(m.x))
print(pyo.value(m.u))
