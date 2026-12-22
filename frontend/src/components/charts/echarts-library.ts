import { BarChart, LineChart, PieChart, SankeyChart } from 'echarts/charts'
import {
  GraphicComponent,
  GridComponent,
  LegendComponent,
  TitleComponent,
  TooltipComponent,
} from 'echarts/components'
import * as echarts from 'echarts/core'
import { SVGRenderer } from 'echarts/renderers'

// Only what the screens draw, so the chunk stays small. SVG, the renderer the server-side
// report images (M8) use too. Loaded lazily by `echart.tsx`.
echarts.use([
  BarChart,
  LineChart,
  PieChart,
  SankeyChart,
  GraphicComponent,
  GridComponent,
  LegendComponent,
  TitleComponent,
  TooltipComponent,
  SVGRenderer,
])

export { echarts }
