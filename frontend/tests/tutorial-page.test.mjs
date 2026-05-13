import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const appSource = readFileSync(resolve('src/App.tsx'), 'utf8');
const pagesSource = readFileSync(resolve('src/pages.tsx'), 'utf8');

function assertIncludes(source, text, message) {
  if (!source.includes(text)) {
    throw new Error(message);
  }
}

assertIncludes(appSource, "key: '/tutorial'", 'sidebar should include /tutorial menu key');
assertIncludes(appSource, '<Link to="/tutorial">平台教程</Link>', 'sidebar should link to 平台教程');
assertIncludes(appSource, 'path="/tutorial"', 'router should expose /tutorial');
assertIncludes(appSource, '<PlatformTutorialPage />', 'router should render PlatformTutorialPage');

assertIncludes(pagesSource, 'export function PlatformTutorialPage()', 'pages should export PlatformTutorialPage');
assertIncludes(pagesSource, '新手上手路径', 'tutorial should explain a beginner path');
assertIncludes(pagesSource, '案例一：高风险交易自动拦截', 'tutorial should include a high-risk transaction case');
assertIncludes(pagesSource, '案例二：中风险交易进入人工审核', 'tutorial should include a manual review case');
assertIncludes(pagesSource, '案例三：CSV 回放验证模型效果', 'tutorial should include a CSV replay case');

assertIncludes(pagesSource, "const DEFAULT_HIGH_RISK_GRAPH_TRANSACTION_ID = '3464421'", 'graph analysis should define a high-risk sample transaction id');
assertIncludes(pagesSource, "params.get('transaction_id') || DEFAULT_HIGH_RISK_GRAPH_TRANSACTION_ID", 'graph analysis should use the high-risk sample only when URL does not provide a transaction id');
assertIncludes(pagesSource, 'const GRAPH_DEPTH_OPTIONS', 'graph analysis should expose graph depth options');
assertIncludes(pagesSource, 'buildGraphLayout(data?.nodes || [], data?.edges || [])', 'graph analysis should compute node coordinates before rendering');
assertIncludes(pagesSource, '<svg className="graph-svg"', 'graph analysis should render real SVG edges');
assertIncludes(pagesSource, 'className="graph-edge-label"', 'graph analysis should render edge relationship labels');
assertIncludes(pagesSource, 'edge.label', 'graph analysis should render backend edge labels');
assertIncludes(pagesSource, 'className="graph-legend"', 'graph analysis should include a graph legend');
if (pagesSource.includes('className="graph-edge"')) {
  throw new Error('graph analysis should not render fixed fake graph-edge divs');
}
