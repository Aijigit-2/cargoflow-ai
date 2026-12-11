import { useState } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import type { Dashboard } from '@/types/analytics'
import { chart } from '@/utils/chartTheme'
import { formatDate } from '@/utils/format'

const short = (iso: string) => formatDate(iso).slice(0, 5)

/** Shipments created vs delivered per day: same unit, one axis, legend + tooltip, table view for accessibility. */
export function DailyChart({ series }: { series: Dashboard['series'] }) {
  const [asTable, setAsTable] = useState(false)
  return (
    <div>
      <div className="mb-2 flex justify-end">
        <button type="button" onClick={() => setAsTable(!asTable)} className="text-xs text-primary hover:text-primary-hover">
          {asTable ? 'Показать график' : 'Показать таблицей'}
        </button>
      </div>
      {asTable ? (
        <div className="max-h-72 overflow-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-muted">
              <tr>
                <th className="py-1 font-medium">Дата</th>
                <th className="py-1 text-right font-medium">Создано</th>
                <th className="py-1 text-right font-medium">Доставлено</th>
              </tr>
            </thead>
            <tbody className="tabular-nums">
              {series.map((p) => (
                <tr key={p.date} className="border-t border-border">
                  <td className="py-1">{formatDate(p.date)}</td>
                  <td className="py-1 text-right">{p.created}</td>
                  <td className="py-1 text-right">{p.delivered}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="h-64" role="img" aria-label="График: создано и доставлено грузов по дням">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={series} margin={{ top: 8, right: 12, bottom: 0, left: -16 }}>
              <CartesianGrid stroke={chart.grid} vertical={false} />
              <XAxis dataKey="date" tickFormatter={short} tick={{ fill: chart.axis, fontSize: 12 }} tickLine={false} axisLine={{ stroke: chart.grid }} minTickGap={16} />
              <YAxis allowDecimals={false} tick={{ fill: chart.axis, fontSize: 12 }} tickLine={false} axisLine={false} />
              <Tooltip labelFormatter={(label) => formatDate(String(label))} contentStyle={{ borderRadius: 8, borderColor: chart.grid, fontSize: 13 }} />
              <Legend iconType="plainline" wrapperStyle={{ fontSize: 13, color: chart.text }} />
              <Line name="Создано" dataKey="created" stroke={chart.series1} strokeWidth={2} dot={series.length <= 7 ? { r: 4 } : false} activeDot={{ r: 5, stroke: '#fff', strokeWidth: 2 }} />
              <Line name="Доставлено" dataKey="delivered" stroke={chart.series2} strokeWidth={2} strokeDasharray="6 3" dot={series.length <= 7 ? { r: 4 } : false} activeDot={{ r: 5, stroke: '#fff', strokeWidth: 2 }} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  )
}
