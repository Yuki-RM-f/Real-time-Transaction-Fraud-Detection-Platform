import { CheckCircleOutlined, CloseCircleOutlined, PauseCircleOutlined, RadarChartOutlined } from '@ant-design/icons';
import { Card, Progress, Space, Tag, Tooltip, Typography } from 'antd';
import type { ReactNode } from 'react';

export function PageTitle({ title, subtitle, extra }: { title: string; subtitle?: string; extra?: ReactNode }) {
  return (
    <div className="page-title">
      <div>
        <Typography.Title level={3}>{title}</Typography.Title>
        {subtitle ? <Typography.Text type="secondary">{subtitle}</Typography.Text> : null}
      </div>
      {extra}
    </div>
  );
}

export function MetricCard({ title, value, suffix, tone = 'default' }: { title: string; value: ReactNode; suffix?: string; tone?: string }) {
  return (
    <Card className={`metric-card metric-${tone}`}>
      <Typography.Text type="secondary">{title}</Typography.Text>
      <div className="metric-value">
        {value}
        {suffix ? <span>{suffix}</span> : null}
      </div>
    </Card>
  );
}

export function RiskBadge({ value }: { value?: string }) {
  const map: Record<string, any> = {
    low: ['success', '低风险'],
    medium: ['warning', '中风险'],
    high: ['error', '高风险']
  };
  const [color, label] = map[value || ''] || ['default', value || '-'];
  return <Tag color={color}>{label}</Tag>;
}

export function ActionBadge({ value }: { value?: string }) {
  const map: Record<string, any> = {
    allow: ['success', '放行', <CheckCircleOutlined key="allow" />],
    review: ['processing', '审核', <PauseCircleOutlined key="review" />],
    block: ['error', '拦截', <CloseCircleOutlined key="block" />]
  };
  const [color, label, icon] = map[value || ''] || ['default', value || '-', null];
  return (
    <Tag color={color} icon={icon}>
      {label}
    </Tag>
  );
}

export function ScoreGauge({ value }: { value?: number }) {
  const percent = Math.round((value || 0) * 100);
  return (
    <Tooltip title={`fraud_score=${(value || 0).toFixed(6)}`}>
      <Progress
        type="circle"
        percent={percent}
        size={78}
        strokeColor={percent >= 94 ? '#d4380d' : percent >= 50 ? '#d48806' : '#237804'}
        format={() => `${percent}%`}
      />
    </Tooltip>
  );
}

export function RuleHitTag({ value }: { value: string }) {
  return (
    <Tag icon={<RadarChartOutlined />} color="geekblue">
      {value}
    </Tag>
  );
}

export function DenseToolbar({ children }: { children: ReactNode }) {
  return <Space className="dense-toolbar" wrap>{children}</Space>;
}
