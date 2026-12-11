import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { chart } from '@/utils/chartTheme'

interface CountBarChartProps {
  data: { label: string; count: number }[]
  ariaLabel: string
  layout?: 'vertical' | 'horizontal'
}

/** A single series of counts: one color, no legend, tooltip on hover, rounded data ends. */
export function CountBarChart({ data, ariaLabel, layout = 'horizontal' }: CountBarChartProps) {
  const horizontalBars = layout === 'vertical'
  const height = horizontalBars ? Math.max(120, data.length * 32 + 24) : 240
  return (
    <div style={{ height }} role="img" aria-label={ariaLabel}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout={layout} margin={{ top: 8, right: 16, bottom: 0, left: horizontalBars ? 8 : -16 }} barCategoryGap={horizontalBars ? 6 : '20%'}>
          <CartesianGrid stroke={chart.grid} horizontal={!horizontalBars} vertical={horizontalBars} />
          {horizontalBars ? (
            <>
              <XAxis type="number" allowDecimals={false} tick={{ fill: chart.axis, fontSize: 12 }} tickLine={false} axisLine={false} />
              <YAxis type="category" dataKey="label" width={110} tick={{ fill: chart.text, fontSize: 12 }} tickLine={false} axisLine={false} />
            </>
          ) : (
            <>
              <XAxis dataKey="label" tick={{ fill: chart.axis, fontSize: 12 }} tickLine={false} axisLine={{ stroke: chart.grid }} />
              <YAxis allowDecimals={false} tick={{ fill: chart.axis, fontSize: 12 }} tickLine={false} axisLine={false} />
            </>
          )}
          <Tooltip cursor={{ fill: chart.grid, opacity: 0.5 }} contentStyle={{ borderRadius: 8, borderColor: chart.grid, fontSize: 13 }} />
          <Bar name="Грузов" dataKey="count" fill={chart.series1} radius={horizontalBars ? [0, 4, 4, 0] : [4, 4, 0, 0]} maxBarSize={28} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
