import {
  ApiOutlined,
  CheckOutlined,
  CloudUploadOutlined,
  DeleteOutlined,
  ExperimentOutlined,
  EyeOutlined,
  PlayCircleOutlined,
  PlusOutlined,
  ReloadOutlined,
  SearchOutlined,
  StopOutlined
} from '@ant-design/icons';
import {
  Alert,
  Button,
  Card,
  Col,
  Descriptions,
  Form,
  Input,
  InputNumber,
  List,
  Modal,
  Row,
  Select,
  Space,
  Statistic,
  Table,
  Tabs,
  Tag,
  Typography,
  message
} from 'antd';
import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from 'recharts';
import { apiDelete, apiGet, apiPost, apiPut } from './api';
import { ActionBadge, DenseToolbar, MetricCard, PageTitle, RiskBadge, RuleHitTag, ScoreGauge } from './components';

const COLORS = ['#237804', '#d48806', '#d4380d', '#1769aa', '#7a3e9d'];
const DEFAULT_HIGH_RISK_GRAPH_TRANSACTION_ID = '3464421';
const GRAPH_DEPTH_OPTIONS = [
  { value: 2, label: '二度关系' },
  { value: 3, label: '三度关系' }
];
const GRAPH_TYPE_LABELS: Record<string, string> = {
  transaction: '交易',
  source: '付款方',
  destination: '收款方',
  card: '银行卡',
  device: '设备',
  email_domain: '邮箱域名',
  address: '地区',
  identity: '身份'
};
const GRAPH_RISK_LABELS: Record<string, string> = {
  low: '低风险',
  medium: '中风险',
  high: '高风险'
};
const GRAPH_NODE_WIDTH = 168;
const GRAPH_NODE_HEIGHT = 74;
const GRAPH_COLUMN_GAP = 260;
const GRAPH_ROW_GAP = 118;

type GraphNode = {
  id: string;
  entity_id: string;
  type: string;
  label: string;
  risk_level: string;
  depth: number;
};

type GraphEdge = {
  source: string;
  target: string;
  type: string;
  label: string;
  risk_level: string;
  depth: number;
};

type GraphLayoutNode = GraphNode & {
  x: number;
  y: number;
};

type GraphLayoutEdge = GraphEdge & {
  sourceNode: GraphLayoutNode;
  targetNode: GraphLayoutNode;
};

function useApi<T = any>(path: string, deps: any[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const reload = () => {
    setLoading(true);
    apiGet<T>(path)
      .then((payload) => {
        setData(payload);
        setError('');
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  };
  useEffect(reload, deps);
  return { data, loading, error, reload };
}

function money(value?: number) {
  return `¥${Number(value || 0).toLocaleString('zh-CN', { maximumFractionDigits: 2 })}`;
}

export function DashboardPage() {
  const { data, loading, reload } = useApi<any>('/dashboard/summary', []);
  const metrics = data?.metrics || {};
  return (
    <>
      <PageTitle
        title="管理驾驶舱"
        subtitle="面向风控负责人展示今日交易、风险处置、预估挽损和主要风险原因。"
        extra={<Button icon={<ReloadOutlined />} onClick={reload}>刷新</Button>}
      />
      <Row gutter={[16, 16]}>
        <Col span={4}><MetricCard title="今日交易量" value={metrics.today_transaction_count || 0} /></Col>
        <Col span={4}><MetricCard title="今日交易金额" value={money(metrics.today_transaction_amount)} tone="blue" /></Col>
        <Col span={4}><MetricCard title="风险交易数" value={metrics.risk_transaction_count || 0} tone="orange" /></Col>
        <Col span={4}><MetricCard title="拦截交易数" value={metrics.blocked_transaction_count || 0} tone="red" /></Col>
        <Col span={4}><MetricCard title="人工审核数" value={metrics.manual_review_count || 0} tone="purple" /></Col>
        <Col span={4}><MetricCard title="预估挽损金额" value={money(metrics.estimated_saved_amount)} tone="green" /></Col>
      </Row>
      <Row gutter={[16, 16]} className="section-grid">
        <Col span={12}>
          <Card title="交易量与风险趋势" loading={loading}>
            <ChartBox>
              <LineChart data={data?.trend || []}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="time" />
                <YAxis />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="transactions" name="交易量" stroke="#1769aa" strokeWidth={2} />
                <Line type="monotone" dataKey="risk" name="风险交易" stroke="#d4380d" strokeWidth={2} />
              </LineChart>
            </ChartBox>
          </Card>
        </Col>
        <Col span={6}>
          <Card title="风险等级分布" loading={loading}>
            <ChartBox>
              <PieChart>
                <Pie data={data?.risk_level_distribution || []} dataKey="value" nameKey="name" outerRadius={94} label>
                  {(data?.risk_level_distribution || []).map((_: any, index: number) => <Cell key={index} fill={COLORS[index % COLORS.length]} />)}
                </Pie>
                <Tooltip />
              </PieChart>
            </ChartBox>
          </Card>
        </Col>
        <Col span={6}>
          <Card title="处置动作分布" loading={loading}>
            <ChartBox>
              <PieChart>
                <Pie data={data?.action_distribution || []} dataKey="value" nameKey="name" innerRadius={42} outerRadius={94} label>
                  {(data?.action_distribution || []).map((_: any, index: number) => <Cell key={index} fill={COLORS[index % COLORS.length]} />)}
                </Pie>
                <Tooltip />
              </PieChart>
            </ChartBox>
          </Card>
        </Col>
        <Col span={14}>
          <Card title="地区风险分布" loading={loading}>
            <div className="region-grid">
              {(data?.region_risk || []).map((item: any) => (
                <div className="region-tile" key={item.region}>
                  <strong>{item.region}</strong>
                  <span>{item.transaction_count} 笔交易</span>
                  <b>{item.risk_score_sum}</b>
                </div>
              ))}
            </div>
          </Card>
        </Col>
        <Col span={10}>
          <Card title="Top 风险原因" loading={loading}>
            <List
              dataSource={data?.top_risk_reasons || []}
              renderItem={(item: any, index) => (
                <List.Item>
                  <Space>
                    <Tag color="blue">{index + 1}</Tag>
                    <RuleHitTag value={item.name} />
                  </Space>
                  <Typography.Text strong>{item.value}</Typography.Text>
                </List.Item>
              )}
            />
          </Card>
        </Col>
      </Row>
    </>
  );
}

export function RealtimeMonitorPage() {
  const { data, reload } = useApi<any>('/realtime/summary', []);
  useEffect(() => {
    const timer = window.setInterval(reload, 5000);
    return () => window.clearInterval(timer);
  }, []);
  const metrics = data?.metrics || {};
  return (
    <div className="monitor-page">
      <div className="monitor-title">
        <div>
          <h1>实时监控大屏</h1>
          <p>交易流入、模型评分、风险告警、地区风险和最近 30 分钟趋势</p>
        </div>
        <div className="monitor-clock">{new Date().toLocaleString('zh-CN')}</div>
      </div>
      <Row gutter={[16, 16]}>
        <Col span={5}><MetricCard title="今日交易量" value={metrics.today_transaction_count || 0} tone="monitor" /></Col>
        <Col span={5}><MetricCard title="风险交易数" value={metrics.risk_transaction_count || 0} tone="monitor" /></Col>
        <Col span={5}><MetricCard title="拦截交易数" value={metrics.blocked_transaction_count || 0} tone="monitor-red" /></Col>
        <Col span={5}><MetricCard title="预估挽损金额" value={money(metrics.estimated_saved_amount)} tone="monitor-green" /></Col>
        <Col span={4}><MetricCard title="平均评分延迟" value="42" suffix="ms" tone="monitor" /></Col>
      </Row>
      <Row gutter={[16, 16]} className="section-grid">
        <Col span={7}>
          <Card className="monitor-card" title="地区风险热区">
            <div className="monitor-map">
              {(data?.region_risk || []).map((item: any) => (
                <div className="map-dot" key={item.region} style={{ transform: `translate(${20 + item.transaction_count % 52}%, ${20 + item.risk_score_sum % 48}%)` }}>
                  <span>{item.region}</span>
                  <b>{item.transaction_count}</b>
                </div>
              ))}
            </div>
          </Card>
        </Col>
        <Col span={10}>
          <Card className="monitor-card" title="实时交易流">
            <List
              className="live-list"
              dataSource={data?.latest_transactions || []}
              renderItem={(item: any) => (
                <List.Item>
                  <Space direction="vertical" size={2}>
                    <Space>
                      <Typography.Text strong>{item.transaction_id}</Typography.Text>
                      <RiskBadge value={item.risk_level} />
                      <ActionBadge value={item.action} />
                    </Space>
                    <Typography.Text type="secondary">{item.source_id} → {item.dest_id} · {money(item.amount)}</Typography.Text>
                  </Space>
                  <Typography.Text>{Number(item.fraud_score || 0).toFixed(4)}</Typography.Text>
                </List.Item>
              )}
            />
          </Card>
        </Col>
        <Col span={7}>
          <Card className="monitor-card" title="风险告警">
            <List
              dataSource={data?.alerts || []}
              renderItem={(item: any) => (
                <List.Item>
                  <List.Item.Meta
                    title={<Link to={`/transactions/${item.transaction_id}`}>{item.transaction_id}</Link>}
                    description={`${item.device_id} · ${item.email_domain} · ${money(item.amount)}`}
                  />
                  <Tag color="red">高风险</Tag>
                </List.Item>
              )}
            />
          </Card>
        </Col>
        <Col span={24}>
          <Card className="monitor-card" title="最近 30 分钟交易与风险趋势">
            <ChartBox height={260}>
              <AreaChart data={data?.trend || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#264260" />
                <XAxis dataKey="time" stroke="#8fb3d9" />
                <YAxis stroke="#8fb3d9" />
                <Tooltip />
                <Area dataKey="transactions" name="交易量" stroke="#46b3ff" fill="#1769aa" fillOpacity={0.25} />
                <Area dataKey="risk" name="风险交易" stroke="#ff8f6b" fill="#d4380d" fillOpacity={0.35} />
              </AreaChart>
            </ChartBox>
          </Card>
        </Col>
      </Row>
    </div>
  );
}

export function TransactionListPage() {
  const [query, setQuery] = useState('');
  const [risk, setRisk] = useState<string>();
  const path = `/transactions?page_size=50${query ? `&transaction_id=${query}` : ''}${risk ? `&risk_level=${risk}` : ''}`;
  const { data, loading, reload } = useApi<any>(path, [query, risk]);
  return (
    <>
      <PageTitle title="交易列表" subtitle="全量交易查询、风险筛选、详情跳转和审核状态查看。" />
      <Card>
        <DenseToolbar>
          <Input.Search placeholder="交易 ID 精确搜索" allowClear onSearch={setQuery} style={{ width: 260 }} />
          <Select placeholder="风险等级" allowClear value={risk} onChange={setRisk} style={{ width: 160 }} options={[
            { value: 'low', label: '低风险' },
            { value: 'medium', label: '中风险' },
            { value: 'high', label: '高风险' }
          ]} />
          <Button icon={<ReloadOutlined />} onClick={reload}>刷新</Button>
        </DenseToolbar>
        <Table
          rowKey="transaction_id"
          loading={loading}
          dataSource={data?.items || []}
          pagination={{ pageSize: 12, total: data?.total || 0 }}
          columns={[
            { title: '交易 ID', dataIndex: 'transaction_id', render: (value: string) => <Link to={`/transactions/${value}`}>{value}</Link> },
            { title: '时间', dataIndex: 'event_time' },
            { title: '付款方', dataIndex: 'source_id' },
            { title: '收款方', dataIndex: 'dest_id' },
            { title: '金额', dataIndex: 'amount', render: money },
            { title: '类型', dataIndex: 'transaction_type' },
            { title: '模型分', dataIndex: 'fraud_score', render: (value: number) => Number(value).toFixed(4) },
            { title: '风险等级', dataIndex: 'risk_level', render: (value: string) => <RiskBadge value={value} /> },
            { title: '处置', dataIndex: 'action', render: (value: string) => <ActionBadge value={value} /> },
            { title: '命中规则', dataIndex: 'hit_rule_count' },
            { title: '审核状态', dataIndex: 'review_status' },
            { title: '操作', render: (_: any, row: any) => <Button size="small" icon={<EyeOutlined />} href={`/transactions/${row.transaction_id}`}>详情</Button> }
          ]}
        />
      </Card>
    </>
  );
}

export function TransactionDetailPage() {
  const { transactionId } = useParams();
  const { data, loading } = useApi<any>(`/transactions/${transactionId}`, [transactionId]);
  const tx = data?.transaction || {};
  const score = data?.score || {};
  return (
    <>
      <PageTitle
        title="交易详情"
        subtitle="基础信息、模型评分、规则命中、风险解释、审核状态和图分析入口。"
        extra={<Button icon={<SearchOutlined />} href={`/graph-analysis?transaction_id=${transactionId}`}>图分析</Button>}
      />
      <Row gutter={[16, 16]}>
        <Col span={16}>
          <Card title="交易基础信息" loading={loading}>
            <Descriptions column={2} bordered size="small" items={[
              { key: 'id', label: '交易 ID', children: tx.transaction_id },
              { key: 'time', label: '交易时间', children: tx.event_time },
              { key: 'amount', label: '金额', children: money(tx.amount) },
              { key: 'type', label: '交易类型', children: tx.transaction_type },
              { key: 'source', label: '付款方', children: tx.source_id },
              { key: 'dest', label: '收款方', children: tx.dest_id },
              { key: 'card', label: '银行卡', children: tx.card_id },
              { key: 'device', label: '设备', children: tx.device_id },
              { key: 'email', label: '邮箱域名', children: tx.email_domain },
              { key: 'address', label: '地区', children: tx.address }
            ]} />
          </Card>
          <Card title="规则命中与风险解释" className="section-card" loading={loading}>
            <Space wrap>
              {(data?.rule_hits || []).map((hit: any) => <RuleHitTag key={hit.hit_id} value={`${hit.rule_name} / ${hit.risk_tag}`} />)}
            </Space>
            <List
              header="Top 风险因子"
              dataSource={score.top_features || []}
              renderItem={(item: any) => <List.Item><span>{item.name}</span><strong>{String(item.value)}</strong></List.Item>}
            />
          </Card>
        </Col>
        <Col span={8}>
          <Card title="模型评分" loading={loading}>
            <div className="score-panel">
              <ScoreGauge value={score.fraud_score} />
              <Space direction="vertical">
                <RiskBadge value={score.risk_level} />
                <ActionBadge value={score.action} />
                <Tag color="blue">{score.model_version}</Tag>
                <Typography.Text type="secondary">评分延迟 {score.score_latency_ms}ms</Typography.Text>
              </Space>
            </div>
          </Card>
          <Card title="审核信息" className="section-card" loading={loading}>
            {data?.review ? <Descriptions column={1} size="small" items={[
              { key: 'status', label: '审核状态', children: data.review.review_status },
              { key: 'result', label: '审核结论', children: data.review.review_result || '-' },
              { key: 'comment', label: '审核备注', children: data.review.review_comment || '-' }
            ]} /> : <Alert type="info" showIcon message="未进入人工审核队列" />}
          </Card>
        </Col>
      </Row>
    </>
  );
}

export function ReviewWorkbenchPage() {
  const { data, loading, reload } = useApi<any>('/reviews?page_size=80', []);
  const decide = async (reviewId: string, result: string) => {
    await apiPost(`/reviews/${reviewId}/decision`, { review_result: result, review_comment: '审核台人工处置' });
    message.success('审核状态已更新');
    reload();
  };
  return (
    <>
      <PageTitle title="人工审核工作台" subtitle="仅处理中风险 review 交易；高风险 block 为终态，不允许人工放行。" extra={<Button icon={<ReloadOutlined />} onClick={reload}>刷新</Button>} />
      <Card>
        <Table
          rowKey="review_id"
          loading={loading}
          dataSource={data?.items || []}
          columns={[
            { title: '审核 ID', dataIndex: 'review_id' },
            { title: '交易 ID', dataIndex: 'transaction_id', render: (value: string) => <Link to={`/transactions/${value}`}>{value}</Link> },
            { title: '金额', dataIndex: 'amount', render: money },
            { title: '风险分', dataIndex: 'fraud_score', render: (value: number) => Number(value).toFixed(4) },
            { title: '风险等级', dataIndex: 'risk_level', render: (value: string) => <RiskBadge value={value} /> },
            { title: '解释标签', dataIndex: 'explanation_tags', render: (tags: string[]) => <Space wrap>{(tags || []).map((tag) => <Tag key={tag}>{tag}</Tag>)}</Space> },
            { title: '状态', dataIndex: 'review_status' },
            {
              title: '操作',
              render: (_: any, row: any) => (
                <Space>
                  <Button size="small" icon={<CheckOutlined />} onClick={() => decide(row.review_id, 'pass')}>通过</Button>
                  <Button size="small" danger icon={<StopOutlined />} onClick={() => decide(row.review_id, 'reject')}>拒绝</Button>
                  <Button size="small" onClick={() => decide(row.review_id, 'upgrade')}>升级</Button>
                </Space>
              )
            }
          ]}
        />
      </Card>
    </>
  );
}

export function RuleListPage() {
  const { data, loading, reload } = useApi<any[]>('/rules', []);
  const [open, setOpen] = useState(false);
  const [form] = Form.useForm();
  const save = async () => {
    await apiPost('/rules', form.getFieldsValue());
    setOpen(false);
    form.resetFields();
    reload();
  };
  const toggle = async (rule: any) => {
    await apiPost(`/rules/${rule.rule_id}/${rule.enabled ? 'disable' : 'enable'}`);
    reload();
  };
  return (
    <>
      <PageTitle title="规则列表" subtitle="规则完整管理，但首版只作为解释，不直接覆盖模型决策。" extra={<Button icon={<PlusOutlined />} type="primary" onClick={() => setOpen(true)}>新建规则</Button>} />
      <Card>
        <Table
          rowKey="rule_id"
          loading={loading}
          dataSource={data || []}
          columns={[
            { title: '规则 ID', dataIndex: 'rule_id' },
            { title: '规则名称', dataIndex: 'rule_name' },
            { title: '规则组', dataIndex: 'rule_group' },
            { title: '类型', dataIndex: 'rule_type' },
            { title: '优先级', dataIndex: 'priority' },
            { title: '风险标签', dataIndex: 'risk_tag', render: (value: string) => <RuleHitTag value={value} /> },
            { title: '严重度', dataIndex: 'severity' },
            { title: '状态', dataIndex: 'enabled', render: (value: boolean) => <Tag color={value ? 'success' : 'default'}>{value ? '启用' : '停用'}</Tag> },
            {
              title: '操作',
              render: (_: any, row: any) => (
                <Space>
                  <Button size="small" onClick={() => toggle(row)}>{row.enabled ? '停用' : '启用'}</Button>
                  <Button size="small" danger icon={<DeleteOutlined />} onClick={async () => { await apiDelete(`/rules/${row.rule_id}`); reload(); }}>删除</Button>
                </Space>
              )
            }
          ]}
        />
      </Card>
      <Modal title="新建解释规则" open={open} onCancel={() => setOpen(false)} onOk={save}>
        <Form form={form} layout="vertical" initialValues={{ priority: 60, severity: 'medium', enabled: true, condition_json: {} }}>
          <Form.Item name="rule_name" label="规则名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="rule_group" label="规则组" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="rule_type" label="规则类型" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="risk_tag" label="风险标签" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="severity" label="严重度"><Select options={[{ value: 'low' }, { value: 'medium' }, { value: 'high' }]} /></Form.Item>
          <Form.Item name="priority" label="优先级"><InputNumber min={1} max={100} style={{ width: '100%' }} /></Form.Item>
        </Form>
      </Modal>
    </>
  );
}

export function RuleSimulatorPage() {
  const [form] = Form.useForm();
  const [result, setResult] = useState<any>();
  const submit = async () => {
    const values = form.getFieldsValue();
    setResult(await apiPost('/rules/simulate', values));
  };
  return (
    <>
      <PageTitle title="规则模拟测试" subtitle="输入交易样本，展示模型分、处置动作、命中规则和模型优先说明。" />
      <Row gutter={[16, 16]}>
        <Col span={10}>
          <Card title="交易样本">
            <Form form={form} layout="vertical" initialValues={{
              transaction_id: 'T_SIM_202605130001',
              event_time: '2026-05-13T10:00:00+08:00',
              source_id: 'U20001',
              dest_id: 'M90001',
              card_id: 'CARD998',
              device_id: 'DEV_RISK_999',
              email_domain: 'tempmail.test',
              amount: 5000,
              transaction_type: 'wallet_transfer'
            }}>
              {['transaction_id', 'event_time', 'source_id', 'dest_id', 'card_id', 'device_id', 'email_domain', 'transaction_type'].map((name) => (
                <Form.Item key={name} name={name} label={name} rules={[{ required: ['transaction_id', 'event_time', 'source_id', 'dest_id', 'transaction_type'].includes(name) }]}>
                  <Input />
                </Form.Item>
              ))}
              <Form.Item name="amount" label="amount" rules={[{ required: true }]}><InputNumber min={1} style={{ width: '100%' }} /></Form.Item>
              <Button type="primary" icon={<ExperimentOutlined />} onClick={submit}>模拟测试</Button>
            </Form>
          </Card>
        </Col>
        <Col span={14}>
          <Card title="模拟输出">
            {result ? (
              <Space direction="vertical" size="large" className="full-width">
                <div className="score-panel">
                  <ScoreGauge value={result.fraud_score} />
                  <Space direction="vertical">
                    <RiskBadge value={result.risk_level} />
                    <ActionBadge value={result.action} />
                    <Typography.Text>{result.decision_note}</Typography.Text>
                  </Space>
                </div>
                <Space wrap>{result.hit_rules.map((rule: any) => <RuleHitTag key={rule.rule_id} value={rule.rule_name} />)}</Space>
              </Space>
            ) : <Alert type="info" showIcon message="填写样本后点击模拟测试" />}
          </Card>
        </Col>
      </Row>
    </>
  );
}

function buildGraphLayout(nodes: GraphNode[], edges: GraphEdge[]) {
  const grouped = nodes.reduce<Record<number, GraphNode[]>>((result, node) => {
    const depth = Number(node.depth || 0);
    result[depth] = [...(result[depth] || []), node];
    return result;
  }, {});
  const typeOrder = ['transaction', 'device', 'card', 'source', 'destination', 'email_domain', 'address'];
  const layoutNodes = Object.entries(grouped).flatMap(([depthText, group]) => {
    const depth = Number(depthText);
    return [...group]
      .sort((left, right) => {
        const leftType = typeOrder.indexOf(left.type);
        const rightType = typeOrder.indexOf(right.type);
        return (leftType === -1 ? 99 : leftType) - (rightType === -1 ? 99 : rightType) || left.entity_id.localeCompare(right.entity_id);
      })
      .map((node, index) => ({
        ...node,
        x: 42 + depth * GRAPH_COLUMN_GAP,
        y: 38 + index * GRAPH_ROW_GAP
      }));
  });
  const nodeMap = new Map(layoutNodes.map((node) => [node.id, node]));
  const layoutEdges = edges
    .map((edge) => {
      const sourceNode = nodeMap.get(edge.source);
      const targetNode = nodeMap.get(edge.target);
      return sourceNode && targetNode ? { ...edge, sourceNode, targetNode } : null;
    })
    .filter(Boolean) as GraphLayoutEdge[];
  const maxDepth = Math.max(0, ...layoutNodes.map((node) => node.depth || 0));
  const maxRows = Math.max(1, ...Object.values(grouped).map((group) => group.length));
  return {
    nodes: layoutNodes,
    edges: layoutEdges,
    width: Math.max(940, 90 + (maxDepth + 1) * GRAPH_COLUMN_GAP),
    height: Math.max(520, 90 + maxRows * GRAPH_ROW_GAP)
  };
}

export function GraphAnalysisPage() {
  const [params] = useSearchParams();
  const [txId, setTxId] = useState(params.get('transaction_id') || DEFAULT_HIGH_RISK_GRAPH_TRANSACTION_ID);
  const [graphDepth, setGraphDepth] = useState(2);
  const [data, setData] = useState<any>();
  const layout = useMemo(() => buildGraphLayout(data?.nodes || [], data?.edges || []), [data]);
  const search = async (nextDepth = graphDepth) => {
    const transactionId = txId.trim();
    if (!transactionId) return;
    setData(await apiGet(`/graph/transactions/${encodeURIComponent(transactionId)}?depth=${nextDepth}&max_nodes=80`));
  };
  useEffect(() => { if (txId) search(); }, []);
  return (
    <>
      <PageTitle title="图关系分析" subtitle="交易 ID 搜索、一度关系、二度关系、风险路径解释和风险染色。" />
      <Card>
        <DenseToolbar>
          <Input value={txId} onChange={(e) => setTxId(e.target.value)} placeholder="输入 transaction_id" style={{ width: 280 }} />
          <Select
            value={graphDepth}
            onChange={(value) => {
              setGraphDepth(value);
              search(value);
            }}
            options={GRAPH_DEPTH_OPTIONS}
            style={{ width: 130 }}
          />
          <Button type="primary" icon={<SearchOutlined />} onClick={() => search()}>搜索</Button>
        </DenseToolbar>
        <Row gutter={[16, 16]} className="section-grid">
          <Col span={16}>
            <div className="graph-canvas-scroll">
              <div className="graph-canvas" style={{ width: layout.width, height: layout.height }}>
                <svg className="graph-svg" width={layout.width} height={layout.height}>
                  <defs>
                    <marker id="graph-arrow" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto" markerUnits="strokeWidth">
                      <path d="M0,0 L0,6 L9,3 z" />
                    </marker>
                  </defs>
                  {layout.edges.map((edge, index) => {
                    const x1 = edge.sourceNode.x + GRAPH_NODE_WIDTH / 2;
                    const y1 = edge.sourceNode.y + GRAPH_NODE_HEIGHT / 2;
                    const x2 = edge.targetNode.x + GRAPH_NODE_WIDTH / 2;
                    const y2 = edge.targetNode.y + GRAPH_NODE_HEIGHT / 2;
                    const labelX = (x1 + x2) / 2;
                    const labelY = (y1 + y2) / 2 - 8 - (index % 2) * 10;
                    return (
                      <g key={`${edge.source}-${edge.target}-${edge.type}`}>
                        <line className={`graph-link risk-${edge.risk_level}`} x1={x1} y1={y1} x2={x2} y2={y2} markerEnd="url(#graph-arrow)" />
                        <text className="graph-edge-label" x={labelX} y={labelY}>{edge.label}</text>
                      </g>
                    );
                  })}
                </svg>
                {layout.nodes.map((node) => (
                  <div
                    className={`graph-node risk-${node.risk_level}`}
                    key={node.id}
                    title={`${GRAPH_TYPE_LABELS[node.type] || node.type} ${node.entity_id} / ${GRAPH_RISK_LABELS[node.risk_level] || node.risk_level} / ${node.depth}度关系`}
                    style={{ left: node.x, top: node.y }}
                  >
                    <div className="graph-node-title">
                      <b>{GRAPH_TYPE_LABELS[node.type] || node.type}</b>
                      <span>{node.depth === 0 ? '根节点' : `${node.depth}度`}</span>
                    </div>
                    <strong>{node.entity_id}</strong>
                    <small>{GRAPH_RISK_LABELS[node.risk_level] || node.risk_level}</small>
                  </div>
                ))}
                <div className="graph-legend">
                  <span><i className="risk-low" />低风险</span>
                  <span><i className="risk-medium" />中风险</span>
                  <span><i className="risk-high" />高风险</span>
                  <span>箭头表示关系方向，列位置表示展开层级</span>
                </div>
              </div>
            </div>
          </Col>
          <Col span={8}>
            <Card title="风险路径解释" size="small">
              <List dataSource={data?.risk_paths || []} renderItem={(item: any) => (
                <List.Item>
                  <Space direction="vertical">
                    <Typography.Text>{item.explanation}</Typography.Text>
                    <Typography.Text type="secondary">{item.path.join(' → ')}</Typography.Text>
                  </Space>
                </List.Item>
              )} />
            </Card>
          </Col>
        </Row>
      </Card>
    </>
  );
}

export function ModelManagementPage() {
  const { data, loading } = useApi<any[]>('/models/compare', []);
  return (
    <>
      <PageTitle title="模型管理" subtitle="当前线上 HGT/GNN 模型与历史模型对比。" />
      <Card>
        <Table
          rowKey="model_version"
          loading={loading}
          dataSource={data || []}
          columns={[
            { title: '模型名称', dataIndex: 'model_name' },
            { title: '类型', dataIndex: 'model_type' },
            { title: '版本', dataIndex: 'model_version' },
            { title: '状态', dataIndex: 'status', render: (value: string) => <Tag color={value === 'online' ? 'green' : 'default'}>{value}</Tag> },
            { title: '阈值', dataIndex: 'threshold' },
            { title: 'ROC-AUC', dataIndex: 'roc_auc' },
            { title: 'AP', dataIndex: 'ap' },
            { title: 'KS', dataIndex: 'ks' },
            { title: 'F1', dataIndex: 'f1' },
            { title: 'Top 10% 审核召回', dataIndex: 'top10_recall' }
          ]}
        />
      </Card>
    </>
  );
}

export function ModelMonitoringPage() {
  const { data, loading } = useApi<any>('/model-monitoring/summary', []);
  const perf = data?.system_performance || {};
  return (
    <>
      <PageTitle title="模型监控" subtitle="模型效果、数据质量、评分链路性能和业务转化指标。" />
      <Row gutter={[16, 16]}>
        <Col span={6}><MetricCard title="AUC" value={data?.model_effect?.roc_auc || '-'} /></Col>
        <Col span={6}><MetricCard title="PSI" value={data?.data_quality?.psi || '-'} tone="orange" /></Col>
        <Col span={6}><MetricCard title="P95 延迟" value={perf.p95_latency_ms || 0} suffix="ms" /></Col>
        <Col span={6}><MetricCard title="模型服务成功率" value={`${((perf.model_service_success_rate || 0) * 100).toFixed(2)}%`} tone="green" /></Col>
      </Row>
      <Row gutter={[16, 16]} className="section-grid">
        <Col span={12}>
          <Card title="分数分布" loading={loading}>
            <ChartBox>
              <BarChart data={data?.score_distribution || []}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="value" fill="#1769aa" />
              </BarChart>
            </ChartBox>
          </Card>
        </Col>
        <Col span={12}>
          <Card title="监控指标">
            <Descriptions bordered size="small" column={1} items={[
              { key: 'missing', label: '特征缺失率', children: data?.data_quality?.feature_missing_rate },
              { key: 'error', label: '字段异常率', children: data?.data_quality?.field_error_rate },
              { key: 'avg', label: '平均评分延迟', children: `${perf.avg_latency_ms || 0}ms` },
              { key: 'p99', label: 'P99 延迟', children: `${perf.p99_latency_ms || 0}ms` }
            ]} />
          </Card>
        </Col>
      </Row>
    </>
  );
}

export function DataIngestionPage() {
  const { data, reload } = useApi<any[]>('/replay-tasks', []);
  const [form] = Form.useForm();
  const submit = async () => {
    const task = await apiPost('/replay-tasks', form.getFieldsValue());
    await apiPost(`/replay-tasks/${task.task_id}/start`);
    message.success('CSV 回放任务已完成');
    reload();
  };
  return (
    <>
      <PageTitle title="数据接入管理" subtitle="实时 API 接入说明和 CSV 回放演示任务。" />
      <Tabs
        items={[
          {
            key: 'api',
            label: '实时 API',
            children: (
              <Card title="POST /api/v1/transactions/score">
                <Alert type="info" showIcon message="外部交易系统通过 HTTP API 提交交易，平台返回 fraud_score、risk_level、action、命中规则和解释标签。" />
                <pre className="code-block">{JSON.stringify({
                  transaction_id: 'T202605120001',
                  event_time: '2026-05-12T15:30:00+08:00',
                  source_id: 'U10001',
                  dest_id: 'M90001',
                  amount: 1280.5,
                  transaction_type: 'wallet_transfer'
                }, null, 2)}</pre>
              </Card>
            )
          },
          {
            key: 'csv',
            label: 'CSV 回放',
            children: (
              <Row gutter={[16, 16]}>
                <Col span={8}>
                  <Card title="新建回放任务">
                    <Form form={form} layout="vertical" initialValues={{
                      file_path: 'data/model_artifacts/hgt_cuda_20260502_v2/scores.csv',
                      replay_speed: 20,
                      limit: 100,
                      model_version: 'hgt_cuda_20260502_v2'
                    }}>
                      <Form.Item name="file_path" label="file_path"><Input /></Form.Item>
                      <Form.Item name="replay_speed" label="replay_speed"><InputNumber min={1} style={{ width: '100%' }} /></Form.Item>
                      <Form.Item name="limit" label="limit"><InputNumber min={1} style={{ width: '100%' }} /></Form.Item>
                      <Form.Item name="model_version" label="model_version"><Input /></Form.Item>
                      <Button type="primary" icon={<CloudUploadOutlined />} onClick={submit}>创建并启动</Button>
                    </Form>
                  </Card>
                </Col>
                <Col span={16}>
                  <Card title="回放任务">
                    <Table rowKey="task_id" dataSource={data || []} columns={[
                      { title: '任务 ID', dataIndex: 'task_id' },
                      { title: '状态', dataIndex: 'status' },
                      { title: '处理条数', dataIndex: 'processed_count' },
                      { title: '倍速', dataIndex: 'replay_speed' },
                      { title: '模型版本', dataIndex: 'model_version' }
                    ]} />
                  </Card>
                </Col>
              </Row>
            )
          }
        ]}
      />
    </>
  );
}

export function PlatformTutorialPage() {
  const beginnerSteps = [
    {
      title: '先看全局风险',
      page: '管理驾驶舱',
      path: '/dashboard',
      note: '确认今日交易量、风险交易数、拦截数和预估挽损是否异常。'
    },
    {
      title: '再看实时告警',
      page: '实时监控大屏',
      path: '/realtime-monitor',
      note: '观察最近交易流、地区风险热区和高风险告警是否集中爆发。'
    },
    {
      title: '定位一笔交易',
      page: '交易列表',
      path: '/transactions',
      note: '按交易 ID 或风险等级筛选，进入详情查看模型分、规则命中和解释标签。'
    },
    {
      title: '处理待审任务',
      page: '人工审核工作台',
      path: '/reviews',
      note: '只处理中风险交易；高风险交易默认直接拦截。'
    },
    {
      title: '验证规则和数据',
      page: '规则模拟测试 / 数据接入管理',
      path: '/rules/simulator',
      note: '用样本交易验证解释规则，再用 CSV 回放观察模型效果。'
    }
  ];

  const pageHints = [
    ['管理驾驶舱', '看整体经营影响：交易量、风险量、拦截量、挽损金额。'],
    ['交易详情', '看单笔证据：模型评分、命中规则、Top 风险因子、审核状态。'],
    ['图关系分析', '看关联风险：付款方、收款方、设备、银行卡之间的风险路径。'],
    ['模型监控', '看模型健康：AUC、PSI、延迟、成功率和分数分布。']
  ];

  return (
    <>
      <PageTitle
        title="平台教程"
        subtitle="按业务人员的日常使用顺序说明平台功能，并给出可直接照着操作的案例。"
      />
      <Alert
        type="info"
        showIcon
        message="平台判断原则：模型先给出 fraud_score 和处置动作，规则主要用于解释、筛选和辅助审核；中风险进入人工审核，高风险直接拦截。"
      />

      <Row gutter={[16, 16]} className="section-grid">
        <Col span={14}>
          <Card title="新手上手路径">
            <div className="tutorial-flow">
              {beginnerSteps.map((step, index) => (
                <div className="tutorial-step" key={step.title}>
                  <Tag color="blue">{index + 1}</Tag>
                  <div>
                    <Typography.Text strong>{step.title}</Typography.Text>
                    <Typography.Paragraph type="secondary">
                      进入 <Link to={step.path}>{step.page}</Link>：{step.note}
                    </Typography.Paragraph>
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </Col>
        <Col span={10}>
          <Card title="页面速查">
            <List
              dataSource={pageHints}
              renderItem={([name, note]) => (
                <List.Item>
                  <Space direction="vertical" size={2}>
                    <Typography.Text strong>{name}</Typography.Text>
                    <Typography.Text type="secondary">{note}</Typography.Text>
                  </Space>
                </List.Item>
              )}
            />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} className="section-grid">
        <Col span={8}>
          <Card className="tutorial-case" title="案例一：高风险交易自动拦截">
            <Typography.Paragraph>
              一笔钱包转账金额为 ¥5,000，设备号为 DEV_RISK_999，邮箱域名是 tempmail.test。
              模型分达到 0.97，高于线上拦截阈值 0.935583，平台会返回 <Tag color="error">拦截</Tag>。
            </Typography.Paragraph>
            <List
              size="small"
              dataSource={[
                '在实时监控大屏看到高风险告警。',
                '进入交易详情查看 fraud_score、命中规则和 Top 风险因子。',
                '因为已是高风险，处置动作保持 block，不进入人工放行流程。'
              ]}
              renderItem={(item) => <List.Item>{item}</List.Item>}
            />
          </Card>
        </Col>
        <Col span={8}>
          <Card className="tutorial-case" title="案例二：中风险交易进入人工审核">
            <Typography.Paragraph>
              一笔交易模型分为 0.72，超过 0.5 但低于 0.935583。平台会返回 <Tag color="processing">审核</Tag>，
              并自动生成一条人工审核任务。
            </Typography.Paragraph>
            <List
              size="small"
              dataSource={[
                '在交易列表筛选“中风险”，打开交易详情。',
                '核对金额、设备、收款方和规则解释是否合理。',
                '到人工审核工作台选择通过、拒绝或升级，并留下业务判断。'
              ]}
              renderItem={(item) => <List.Item>{item}</List.Item>}
            />
          </Card>
        </Col>
        <Col span={8}>
          <Card className="tutorial-case" title="案例三：CSV 回放验证模型效果">
            <Typography.Paragraph>
              需要演示模型上线后的批量交易处理时，进入数据接入管理，使用默认文件
              <Typography.Text code>data/model_artifacts/hgt_cuda_20260502_v2/scores.csv</Typography.Text>。
            </Typography.Paragraph>
            <List
              size="small"
              dataSource={[
                '保留默认回放速度 20、处理条数 100。',
                '点击创建并启动，平台会写入交易、评分和审核任务。',
                '回到管理驾驶舱和模型监控，查看风险量、拦截量和分数分布变化。'
              ]}
              renderItem={(item) => <List.Item>{item}</List.Item>}
            />
          </Card>
        </Col>
      </Row>
    </>
  );
}

function ChartBox({ children, height = 300 }: { children: any; height?: number }) {
  return (
    <div style={{ width: '100%', height }}>
      <ResponsiveContainer>{children}</ResponsiveContainer>
    </div>
  );
}
