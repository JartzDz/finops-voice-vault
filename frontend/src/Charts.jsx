import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { axisMoney, money } from './format'

const providerColors = ['#a68aff', '#48dac0', '#739eff', '#e58bc5', '#f5bf77']
const tooltipStyles = {
  contentStyle: { background: '#19192d', border: '1px solid #35324a', borderRadius: 10 },
  labelStyle: { color: '#f4f1ff' },
  itemStyle: { color: '#dcd6ee' },
}

export function DepartmentChart({ rows }) {
  const data = rows.map((row) => ({ id: row.id, name: row.name, amount: Number(row.current_spending) }))
    .sort((a, b) => b.amount - a.amount)

  return (
    <>
      <div className="department-chart">
        <ResponsiveContainer width="100%" height={Math.max(196, data.length * 37 + 34)} minWidth={0} initialDimension={{ width: 400, height: 196 }}>
          <BarChart layout="vertical" data={data} margin={{ left: 0, right: 12, top: 5, bottom: 0 }} accessibilityLayer>
            <defs><linearGradient id="spend-gradient"><stop offset="0%" stopColor="#7654e6" /><stop offset="100%" stopColor="#b698ff" /></linearGradient></defs>
            <CartesianGrid stroke="#2c2a42" strokeDasharray="3 5" horizontal={false} />
            <XAxis type="number" tickFormatter={axisMoney} tick={{ fill: '#a6a2be', fontSize: 12 }} axisLine={false} tickLine={false} />
            <YAxis type="category" dataKey="name" width={108} tickFormatter={(value) => value.length > 14 ? `${value.slice(0, 13)}…` : value} tick={{ fill: '#c1bdd7', fontSize: 12 }} axisLine={false} tickLine={false} />
            <Tooltip {...tooltipStyles} cursor={{ fill: '#262240' }} formatter={(value) => [money(value), 'Spend']} />
            <Bar dataKey="amount" fill="url(#spend-gradient)" barSize={16} radius={4} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <details className="data-details">
        <summary>Department totals</summary>
        <ul className="chart-values">{data.map((entry) => <li key={entry.id}><span>{entry.name}</span><strong>{money(entry.amount)}</strong></li>)}</ul>
      </details>
    </>
  )
}

function providerTotals(records) {
  const totals = new Map()
  for (const record of records) {
    const provider = record.provider_name
    totals.set(provider, (totals.get(provider) ?? 0) + Number(record.effective_cost))
  }
  return [...totals].map(([name, amount]) => ({ name, amount })).sort((a, b) => b.amount - a.amount)
}

export function ProviderChart({ records, total }) {
  const data = providerTotals(records)
  const canShowDonut = Number(total) > 0 && data.every((entry) => entry.amount >= 0)
  const maxMagnitude = Math.max(...data.map((entry) => Math.abs(entry.amount)))

  return (
    <>
      {canShowDonut && (
        <div className="donut-wrap">
          <ResponsiveContainer width="100%" height={158} minWidth={0} initialDimension={{ width: 230, height: 158 }}>
            <PieChart accessibilityLayer>
              <Pie data={data} dataKey="amount" nameKey="name" startAngle={90} endAngle={-270} innerRadius={49} outerRadius={68} paddingAngle={data.filter((entry) => entry.amount > 0).length > 1 ? 4 : 0} stroke="none" isAnimationActive={false}>
                {data.map((entry, index) => <Cell key={entry.name} fill={providerColors[index % providerColors.length]} />)}
              </Pie>
              <Tooltip {...tooltipStyles} formatter={(value) => money(value)} />
            </PieChart>
          </ResponsiveContainer>
          <div className="donut-label" aria-hidden="true"><strong>{axisMoney(Number(total))}</strong><span>Total spend</span></div>
        </div>
      )}
      <ul className="chart-values provider-values">
        {data.map((entry, index) => (
          <li key={entry.name}>
            <span><i style={{ background: providerColors[index % providerColors.length] }} />{entry.name}</span>
            <strong>{money(entry.amount)}</strong>
            {!canShowDonut && maxMagnitude > 0 && (
              <div className="signed-bar" aria-hidden="true"><i style={{ width: `${Math.abs(entry.amount) / maxMagnitude * 50}%`, background: providerColors[index % providerColors.length], [entry.amount < 0 ? 'right' : 'left']: '50%' }} /></div>
            )}
          </li>
        ))}
      </ul>
    </>
  )
}
