#!/usr/bin/env python3
import os
import textwrap

# Map of filepath → file contents
files = {
    # Project descriptor
    'frontend/package.json': textwrap.dedent('''\
        {
          "name": "anomalyzer-frontend",
          "version": "0.1.0",
          "private": true,
          "scripts": {
            "dev": "vite",
            "build": "vite build",
            "serve": "vite preview"
          },
          "dependencies": {
            "react": "^18.2.0",
            "react-dom": "^18.2.0",
            "@mui/material": "^5.11.0",
            "@mui/icons-material": "^5.11.0",
            "@mui/x-data-grid": "^5.17.0",
            "axios": "^1.2.0",
            "react-router-dom": "^6.4.0",
            "recharts": "^2.1.9"
          },
          "devDependencies": {
            "vite": "^4.0.0",
            "@vitejs/plugin-react": "^3.0.0"
          }
        }
    '''),

    # Vite configuration
    'frontend/vite.config.js': textwrap.dedent('''\
        import { defineConfig } from 'vite'
        import react from '@vitejs/plugin-react'

        // https://vitejs.dev/config/
        export default defineConfig({
          plugins: [react()],
          server: {
            port: 3000
          }
        })
    '''),

    # Docker ignore
    'frontend/.dockerignore': textwrap.dedent('''\
        node_modules
        dist
        .git
        Dockerfile*
        *.log
    '''),

    # Dev-mode Dockerfile
    'frontend/Dockerfile.dev': textwrap.dedent('''\
        FROM node:18-alpine
        WORKDIR /app

        COPY package.json package-lock.json ./
        RUN npm ci

        COPY . .

        ENV CHOKIDAR_USEPOLLING=true
        EXPOSE 3000
        CMD ["npm", "run", "dev"]
    '''),

    # Application entrypoint
    'frontend/src/main.jsx': textwrap.dedent('''\
        import React from 'react'
        import ReactDOM from 'react-dom/client'
        import { BrowserRouter } from 'react-router-dom'
        import App from './App'
        import CssBaseline from '@mui/material/CssBaseline'
        import './App.css'

        ReactDOM.createRoot(document.getElementById('root')).render(
          <React.StrictMode>
            <CssBaseline />
            <BrowserRouter>
              <App />
            </BrowserRouter>
          </React.StrictMode>
        )
    '''),

    # API wrapper
    'frontend/src/api.js': textwrap.dedent('''\
        import axios from 'axios'

        const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000'

        export const startSimulation = () =>
          axios.post(`${API_BASE}/simulation/start`, {
            bucket: 'your-bucket',
            prefix: 'metrics/',
            last_hours: 1,
          })

        export const stopSimulation = () =>
          axios.post(`${API_BASE}/simulation/stop`)

        export const getSimulationStatus = () =>
          axios.get(`${API_BASE}/simulation/status`)

        export const getAllPods = () =>
          axios.get(`${API_BASE}/pods/all`)

        export const getModelInfo = () =>
          axios.get(`${API_BASE}/model/info`)

        export const getPodFeatureContribs = (podId) =>
          axios.get(`${API_BASE}/pods/${podId}/feature_contribs`)

        export const trainModel = (models = ['SGDClassifier']) =>
          axios.post(`${API_BASE}/train/train_model`, { models })

        export const getTrainingPlot = () =>
          axios.get(`${API_BASE}/plot/run`, { responseType: 'blob' })
    '''),

    # Top‑level App component and routing
    'frontend/src/App.jsx': textwrap.dedent('''\
        import React from 'react'
        import { Routes, Route, NavLink } from 'react-router-dom'
        import Container from '@mui/material/Container'
        import Tabs from '@mui/material/Tabs'
        import Tab from '@mui/material/Tab'

        import Dashboard from './pages/Dashboard'
        import PodDetails from './pages/PodDetails'
        import TrainGraphs from './pages/TrainGraphs'

        export default function App() {
          const [tab, setTab] = React.useState(0)

          return (
            <Container maxWidth="lg" sx={{ py: 4 }}>
              <Tabs value={tab} onChange={(_, v) => setTab(v)} aria-label="nav tabs">
                <Tab label="Dashboard" component={NavLink} to="/" />
                <Tab label="Train & Graphs" component={NavLink} to="/train" />
              </Tabs>
              <Routes>
                <Route path="/" element={<Dashboard />} />
                <Route path="/pod/:podId" element={<PodDetails />} />
                <Route path="/train" element={<TrainGraphs />} />
              </Routes>
            </Container>
          )
        }
    '''),

    # Global styles
    'frontend/src/App.css': textwrap.dedent('''\
        /* App.css */
        body {
          margin: 0;
          font-family: 'Roboto', sans-serif;
        }
    '''),

    # Simulation control buttons
    'frontend/src/components/SimulationControl.jsx': textwrap.dedent('''\
        import React from 'react'
        import Button from '@mui/material/Button'
        import Stack from '@mui/material/Stack'
        import { startSimulation, stopSimulation, getSimulationStatus } from '../api'
        import Typography from '@mui/material/Typography'

        export default function SimulationControl({ onStatusChange }) {
          const [running, setRunning] = React.useState(false)

          React.useEffect(() => {
            const poll = async () => {
              const { data } = await getSimulationStatus()
              setRunning(data.running)
              onStatusChange(data.running)
            }
            poll()
            const id = setInterval(poll, 2000)
            return () => clearInterval(id)
          }, [])

          return (
            <Stack direction="row" spacing={2} alignItems="center" mb={2}>
              <Button variant="contained" onClick={startSimulation}>
                ▶ Start Simulation
              </Button>
              <Button variant="outlined" color="error" onClick={stopSimulation}>
                ■ Stop Simulation
              </Button>
              <Typography>Simulation running: {running ? 'Yes' : 'No'}</Typography>
            </Stack>
          )
        }
    '''),

    # Pod list in dashboard
    'frontend/src/components/PodList.jsx': textwrap.dedent('''\
        import React from 'react'
        import Stack from '@mui/material/Stack'
        import Button from '@mui/material/Button'
        import { useNavigate } from 'react-router-dom'

        export default function PodList({ pods, threshold }) {
          const nav = useNavigate()
          return (
            <Stack spacing={1}>
              {pods.map(({ pod_id, anomaly_count }) => {
                let color = 'success'
                if (anomaly_count > 0 && anomaly_count < threshold) color = 'warning'
                if (anomaly_count >= threshold) color = 'error'
                return (
                  <Button
                    key={pod_id}
                    variant="outlined"
                    color={color}
                    onClick={() => nav(`/pod/${encodeURIComponent(pod_id)}`)}
                  >
                    {pod_id} (count: {anomaly_count})
                  </Button>
                )
              })}
              {!pods.length && <div>No pods tracked yet.</div>}
            </Stack>
          )
        }
    '''),

    # Model info datagrid
    'frontend/src/components/ModelInfo.jsx': textwrap.dedent('''\
        import React from 'react'
        import { DataGrid } from '@mui/x-data-grid'
        import Typography from '@mui/material/Typography'
        import Box from '@mui/material/Box'

        export default function ModelInfo({ info }) {
          const rows = Object.entries(info.coefficients || {}).map(([field, coef], id) => ({
            id, field, coef
          }))
          return (
            <Box mt={4}>
              <Typography variant="h6">Model Information</Typography>
              <Typography>Model: {info.model_name}</Typography>
              <Typography>Version: {info.version}</Typography>
              <Typography>Anomaly Threshold: {info.anomaly_threshold_count}</Typography>
              {rows.length ? (
                <div style={{ height: 300, marginTop: 16 }}>
                  <DataGrid
                    rows={rows}
                    columns={[{ field: 'field' }, { field: 'coef', headerName: 'Coefficient', flex: 1 }]}
                    pageSize={5}
                  />
                </div>
              ) : (
                <Typography>No coefficient data available.</Typography>
              )}
            </Box>
          )
        }
    '''),

    # Loader spinner
    'frontend/src/components/Loader.jsx': textwrap.dedent('''\
        import React from 'react'
        import Box from '@mui/material/Box'
        import CircularProgress from '@mui/material/CircularProgress'

        export default function Loader() {
          return (
            <Box display="flex" justifyContent="center" alignItems="center" mt={2}>
              <CircularProgress />
            </Box>
          )
        }
    '''),

    # Dashboard page
    'frontend/src/pages/Dashboard.jsx': textwrap.dedent('''\
        import React from 'react'
        import { getAllPods, getModelInfo } from '../api'
        import SimulationControl from '../components/SimulationControl'
        import PodList from '../components/PodList'
        import ModelInfo from '../components/ModelInfo'

        export default function Dashboard() {
          const [pods, setPods] = React.useState([])
          const [info, setInfo] = React.useState({ coefficients: {} })

          const fetchData = async () => {
            const [podsRes, infoRes] = await Promise.all([getAllPods(), getModelInfo()])
            setPods(podsRes.data)
            setInfo(infoRes.data)
          }

          React.useEffect(() => {
            fetchData()
            const id = setInterval(fetchData, 2000)
            return () => clearInterval(id)
          }, [])

          return (
            <>
              <SimulationControl onStatusChange={() => {}} />
              <PodList pods={pods} threshold={info.anomaly_threshold_count || 1} />
              <ModelInfo info={info} />
            </>
          )
        }
    '''),

    # Pod details page
    'frontend/src/pages/PodDetails.jsx': textwrap.dedent('''\
        import React from 'react'
        import { useParams } from 'react-router-dom'
        import { getPodFeatureContribs } from '../api'
        import Typography from '@mui/material/Typography'
        import { PieChart, Pie, Cell, Tooltip, Legend } from 'recharts'
        import Loader from '../components/Loader'

        const COLORS = ['#0088FE', '#00C49F', '#FFBB28', '#FF8042', '#AA336A', '#6633AA']

        export default function PodDetails() {
          const { podId } = useParams()
          const [detail, setDetail] = React.useState(null)
          const [loading, setLoading] = React.useState(true)

          React.useEffect(() => {
            getPodFeatureContribs(podId)
              .then(r => setDetail(r.data))
              .catch(() => setDetail(null))
              .finally(() => setLoading(false))
          }, [podId])

          if (loading) return <Loader />
          if (!detail) return <Typography color="error">No data for pod {podId}</Typography>

          const data = Object.entries(detail.contributions || {})
            .filter(([, v]) => v && !isNaN(v))
            .map(([name, val]) => ({ name, value: Math.abs(val) }))

          return (
            <>
              <Typography variant="h5">Pod: {detail.pod_id}</Typography>
              <Typography>Anomaly Count: {detail.anomaly_count}</Typography>
              <Typography>Last Anomaly: {detail.last_anomaly_timestamp || 'N/A'}</Typography>

              {data.length ? (
                <PieChart width={400} height={300}>
                  <Pie
                    data={data}
                    dataKey="value"
                    nameKey="name"
                    label
                    outerRadius={120}
                    fill="#8884d8"
                  >
                    {data.map((_, i) => (
                      <Cell key={i} fill={COLORS[i % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              ) : (
                <Typography>No feature contributions to display.</Typography>
              )}
            </>
          )
        }
    '''),

    # Training graphs page
    'frontend/src/pages/TrainGraphs.jsx': textwrap.dedent('''\
        import React from 'react'
        import Button from '@mui/material/Button'
        import Typography from '@mui/material/Typography'
        import Box from '@mui/material/Box'
        import { trainModel, getTrainingPlot } from '../api'
        import Loader from '../components/Loader'

        export default function TrainGraphs() {
          const [plotUrl, setPlotUrl] = React.useState(null)
          const [loading, setLoading] = React.useState(false)

          const handleTrain = async () => {
            setLoading(true)
            await trainModel()
            setTimeout(fetchPlot, 2000)
          }

          const fetchPlot = async () => {
            try {
              const resp = await getTrainingPlot()
              const url = URL.createObjectURL(resp.data)
              setPlotUrl(url)
            } catch {
              setPlotUrl(null)
            } finally {
              setLoading(false)
            }
          }

          React.useEffect(() => {
            fetchPlot()
          }, [])

          return (
            <Box>
              <Typography variant="h6">Training Controls & Metrics</Typography>
              <Button variant="contained" onClick={handleTrain} disabled={loading}>
                🚀 Train Model
              </Button>
              {loading && <Loader />}
              <Box mt={4}>
                <Typography variant="h6">Training Graphs</Typography>
                {plotUrl ? (
                  <img src={plotUrl} alt="Training plot" style={{ maxWidth: '100%' }} />
                ) : (
                  <Typography>No training graphs available.</Typography>
                )}
              </Box>
            </Box>
          )
        }
    '''),
}

def main():
    for path, content in files.items():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
    print("✅ Frontend scaffold with dev Dockerfile created under ./frontend")

if __name__ == '__main__':
    main()
