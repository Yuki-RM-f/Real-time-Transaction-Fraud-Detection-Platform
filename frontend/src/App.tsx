import {
  AlertOutlined,
  ApiOutlined,
  ApartmentOutlined,
  AuditOutlined,
  BarChartOutlined,
  BookOutlined,
  DashboardOutlined,
  DatabaseOutlined,
  DeploymentUnitOutlined,
  FundProjectionScreenOutlined,
  MonitorOutlined,
  TableOutlined
} from '@ant-design/icons';
import { Layout, Menu, Typography } from 'antd';
import { Link, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { BrowserRouter } from 'react-router-dom';
import {
  DashboardPage,
  DataIngestionPage,
  GraphAnalysisPage,
  ModelManagementPage,
  ModelMonitoringPage,
  PlatformTutorialPage,
  RealtimeMonitorPage,
  ReviewWorkbenchPage,
  RuleListPage,
  RuleSimulatorPage,
  TransactionDetailPage,
  TransactionListPage
} from './pages';

const { Header, Content, Sider } = Layout;

function Shell() {
  const location = useLocation();
  const selectedKey = location.pathname.startsWith('/transactions/')
    ? '/transactions'
    : location.pathname;

  return (
    <Layout className="app-shell">
      <Sider width={236} className="app-sider">
        <div className="brand">
          <div className="brand-mark">F</div>
          <div>
            <Typography.Text strong>实时交易欺诈检测平台</Typography.Text>
            <span>HGT/GNN 风控演示</span>
          </div>
        </div>
        <Menu
          mode="inline"
          selectedKeys={[selectedKey]}
          items={[
            {
              key: 'overview',
              label: '风控概览',
              icon: <DashboardOutlined />,
              children: [
                { key: '/dashboard', label: <Link to="/dashboard">管理驾驶舱</Link>, icon: <BarChartOutlined /> },
                { key: '/realtime-monitor', label: <Link to="/realtime-monitor">实时监控大屏</Link>, icon: <MonitorOutlined /> }
              ]
            },
            {
              key: 'transactions',
              label: '交易中心',
              icon: <TableOutlined />,
              children: [
                { key: '/transactions', label: <Link to="/transactions">交易列表</Link> }
              ]
            },
            { key: '/reviews', label: <Link to="/reviews">人工审核工作台</Link>, icon: <AuditOutlined /> },
            {
              key: 'rules',
              label: '规则中心',
              icon: <AlertOutlined />,
              children: [
                { key: '/rules', label: <Link to="/rules">规则列表</Link> },
                { key: '/rules/simulator', label: <Link to="/rules/simulator">规则模拟测试</Link> }
              ]
            },
            { key: '/graph-analysis', label: <Link to="/graph-analysis">图关系分析</Link>, icon: <ApartmentOutlined /> },
            {
              key: 'models',
              label: '模型中心',
              icon: <DeploymentUnitOutlined />,
              children: [
                { key: '/models', label: <Link to="/models">模型管理</Link> },
                { key: '/model-monitoring', label: <Link to="/model-monitoring">模型监控</Link> }
              ]
            },
            { key: '/data-ingestion', label: <Link to="/data-ingestion">数据接入管理</Link>, icon: <DatabaseOutlined /> },
            { key: '/tutorial', label: <Link to="/tutorial">平台教程</Link>, icon: <BookOutlined /> }
          ]}
        />
      </Sider>
      <Layout>
        <Header className="app-header">
          <div>
            <Typography.Title level={4}>泛金融实时交易风控平台</Typography.Title>
            <Typography.Text type="secondary">
              模型优先决策，规则用于解释；中风险进入审核，高风险直接拦截
            </Typography.Text>
          </div>
          <div className="header-status">
            <ApiOutlined />
            <span>FastAPI / HGT artifact-backed</span>
            <FundProjectionScreenOutlined />
            <span>阈值 0.935583</span>
          </div>
        </Header>
        <Content className={selectedKey === '/realtime-monitor' ? 'app-content dark-content' : 'app-content'}>
          <Routes>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/realtime-monitor" element={<RealtimeMonitorPage />} />
            <Route path="/transactions" element={<TransactionListPage />} />
            <Route path="/transactions/:transactionId" element={<TransactionDetailPage />} />
            <Route path="/reviews" element={<ReviewWorkbenchPage />} />
            <Route path="/rules" element={<RuleListPage />} />
            <Route path="/rules/simulator" element={<RuleSimulatorPage />} />
            <Route path="/graph-analysis" element={<GraphAnalysisPage />} />
            <Route path="/models" element={<ModelManagementPage />} />
            <Route path="/model-monitoring" element={<ModelMonitoringPage />} />
            <Route path="/data-ingestion" element={<DataIngestionPage />} />
            <Route path="/tutorial" element={<PlatformTutorialPage />} />
          </Routes>
        </Content>
      </Layout>
    </Layout>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <Shell />
    </BrowserRouter>
  );
}
