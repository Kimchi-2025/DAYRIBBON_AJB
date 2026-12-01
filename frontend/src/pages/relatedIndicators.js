// Static comparison prompts, not measured correlation or causal claims.
// Array order is priority. Only stored catalog entries can be displayed.
const CONTEXT = {
  BTCUSDT: ['암호화폐 시장', '비트코인 현물 흐름 참고'],
  ETHUSDT: ['암호화폐 시장', '이더리움 현물 흐름 참고'],
  KOSPI: ['국내 증시', '국내 대형주 시장 흐름 참고'],
  KOSDAQ: ['국내 증시', '국내 성장주 시장 흐름 참고'],
  SP500: ['미국 증시', '미국 대표 주식시장 흐름 참고'],
  NASDAQ100: ['미국 기술주', '미국 대형 기술주 시장 흐름 참고'],
  WTI_FRED: ['원유 가격', 'WTI 현물 기준가격 참고'],
  BRENT_FRED: ['원유 가격', '브렌트유 현물 기준가격 참고'],
  XAUUSD: ['금 가격', '금 현물 가격 흐름 참고'],
  WTIUSD: ['원유 상품', 'WTI 상품 시세를 현물 기준가격과 구분해 참고'],
  UKOUSD: ['원유 상품', '브렌트유 상품 시세를 현물 기준가격과 구분해 참고'],
  '005930.KS': ['반도체 주식', '삼성전자 주가 흐름 참고'],
  '000660.KS': ['반도체 주식', 'SK하이닉스 주가 흐름 참고'],
  USD_KRW: ['환율환경', '원화와 달러의 교환 비율 참고'],
  KR_POLICY_RATE: ['금리환경', '한국은행 기준금리 흐름 참고'],
  KR_GOV_3Y: ['국내 단기금리', '한국 3년 국채 수익률 참고'],
  KR_GOV_10Y: ['국내 장기금리', '한국 10년 국채 수익률 참고'],
  KR_CPI_2020: ['소비자물가', '한국 소비자물가지수 수준 참고'],
  KR_REAL_GDP_QOQ: ['국내 성장', '한국 실질 GDP 전기비 참고'],
  UST_2Y: ['미국 단기금리', '미국 2년 국채 수익률 참고'],
  UST_10Y: ['미국 장기금리', '미국 10년 국채 수익률 참고'],
  BAMLH0A0HYM2: ['신용 위험', '미국 하이일드 채권 스프레드 참고'],
  NFCI: ['금융 여건', '미국 금융환경지수 참고'],
  CUUR0000SA0: ['미국 물가', '미국 소비자물가지수 수준 참고'],
  CUUR0000SA0L1E: ['미국 근원 물가', '식품·에너지 제외 미국 소비자물가지수 참고'],
  CES0000000001: ['미국 고용', '미국 비농업 고용 규모 참고'],
  LNS14000000: ['미국 실업', '미국 실업률 참고'],
  DTWEXBGS: ['달러환경', '미국 광의 달러지수 참고'],
  DFF: ['미국 단기금리', '실효 연방기금금리 참고'],
  PCEPILFE: ['미국 근원 물가', '식품·에너지 제외 PCE 물가지수 수준 참고'],
  GDPC1: ['미국 성장', '미국 실질 GDP 수준 참고'],
  RSAFS: ['미국 소비', '미국 소매판매액 참고'],
  INDPRO: ['미국 생산', '미국 산업생산지수 참고'],
  ICSA: ['미국 고용', '신규 실업수당 청구 건수 참고'],
  PPIFIS: ['미국 생산자물가', '미국 최종수요 PPI 수준 참고'],
  KR_EXPORTS_USD: ['국내 수출', '한국의 월별 통관 수출액 참고'],
  KR_IMPORTS_USD: ['국내 수입', '한국의 월별 통관 수입액 참고'],
  KR_MANUFACTURING_PRODUCTION: ['국내 생산', '한국 제조업 생산지수 참고'],
  KR_RETAIL_SALES_INDEX: ['국내 소비', '한국 소매판매액 불변지수 참고'],
  KR_EQUIPMENT_INVESTMENT_INDEX: ['국내 투자', '한국 설비투자지수 참고'],
  KR_CCSI: ['소비심리', '가계의 소비심리 변화 참고'],
  KR_CBSI: ['기업심리', '전산업 기업심리지수 실적 참고'],
  KR_PPI_2020: ['국내 생산자물가', '한국 생산자물가지수 참고'],
  KR_UNEMPLOYMENT_RATE: ['고용환경', '한국 전체 실업률 참고'],
};

const PREFERRED = {
  BTCUSDT: ['ETHUSDT', 'DTWEXBGS', 'DFF', 'SP500'],
  ETHUSDT: ['BTCUSDT', 'NASDAQ100', 'DFF', 'DTWEXBGS'],
  KOSPI: ['KOSDAQ', 'SP500', 'USD_KRW', 'UST_10Y', 'KR_EXPORTS_USD'],
  KOSDAQ: ['KOSPI', 'NASDAQ100', 'KR_GOV_3Y', 'KR_CBSI'],
  SP500: ['NASDAQ100', 'KOSPI', 'UST_10Y', 'DFF', 'BAMLH0A0HYM2'],
  NASDAQ100: ['SP500', 'UST_10Y', 'DFF', 'BTCUSDT'],
  WTI_FRED: ['BRENT_FRED', 'KR_IMPORTS_USD', 'KR_PPI_2020'],
  BRENT_FRED: ['WTI_FRED', 'KR_IMPORTS_USD', 'KR_PPI_2020'],
  XAUUSD: ['DTWEXBGS', 'UST_10Y', 'SP500'],
  WTIUSD: ['WTI_FRED', 'BRENT_FRED', 'KR_IMPORTS_USD'],
  UKOUSD: ['BRENT_FRED', 'WTI_FRED', 'KR_IMPORTS_USD'],
  '005930.KS': ['000660.KS', 'KOSPI', 'NASDAQ100', 'KR_EXPORTS_USD'],
  '000660.KS': ['005930.KS', 'KOSPI', 'NASDAQ100', 'KR_EXPORTS_USD'],
  USD_KRW: ['KR_EXPORTS_USD', 'KR_IMPORTS_USD', 'DTWEXBGS', 'KOSPI'],
  KR_POLICY_RATE: ['KR_GOV_3Y', 'KR_CPI_2020', 'KR_RETAIL_SALES_INDEX', 'KOSPI'],
  KR_GOV_3Y: ['KR_POLICY_RATE', 'KR_GOV_10Y', 'USD_KRW', 'KOSPI'],
  KR_GOV_10Y: ['KR_GOV_3Y', 'UST_10Y', 'KOSPI', 'KR_REAL_GDP_QOQ'],
  KR_CPI_2020: ['KR_PPI_2020', 'KR_POLICY_RATE', 'KR_RETAIL_SALES_INDEX', 'KR_CCSI'],
  KR_REAL_GDP_QOQ: ['KR_MANUFACTURING_PRODUCTION', 'KR_EXPORTS_USD', 'KR_RETAIL_SALES_INDEX', 'KR_CBSI'],
  UST_2Y: ['DFF', 'UST_10Y', 'SP500', 'USD_KRW'],
  UST_10Y: ['UST_2Y', 'SP500', 'NASDAQ100', 'XAUUSD', 'USD_KRW'],
  BAMLH0A0HYM2: ['NFCI', 'ICSA', 'SP500', 'UST_10Y'],
  NFCI: ['BAMLH0A0HYM2', 'SP500', 'DFF', 'UST_10Y'],
  CUUR0000SA0: ['CUUR0000SA0L1E', 'PCEPILFE', 'UST_2Y', 'DTWEXBGS'],
  CUUR0000SA0L1E: ['CUUR0000SA0', 'PCEPILFE', 'PPIFIS', 'UST_2Y'],
  CES0000000001: ['LNS14000000', 'ICSA', 'DFF', 'SP500'],
  LNS14000000: ['CES0000000001', 'ICSA', 'DFF', 'RSAFS'],
  DTWEXBGS: ['USD_KRW', 'UST_10Y', 'SP500', 'XAUUSD'],
  DFF: ['UST_2Y', 'UST_10Y', 'SP500', 'BAMLH0A0HYM2'],
  PCEPILFE: ['CUUR0000SA0L1E', 'CUUR0000SA0', 'DFF', 'PPIFIS'],
  GDPC1: ['INDPRO', 'RSAFS', 'CES0000000001', 'SP500'],
  RSAFS: ['GDPC1', 'CUUR0000SA0', 'CES0000000001', 'SP500'],
  INDPRO: ['KR_EXPORTS_USD', 'KR_MANUFACTURING_PRODUCTION', 'GDPC1', 'SP500'],
  ICSA: ['CES0000000001', 'LNS14000000', 'BAMLH0A0HYM2', 'NFCI'],
  PPIFIS: ['CUUR0000SA0', 'PCEPILFE', 'WTI_FRED', 'DFF'],
  KR_EXPORTS_USD: ['USD_KRW', 'INDPRO', 'KR_MANUFACTURING_PRODUCTION', 'KR_CBSI', 'NASDAQ100'],
  KR_IMPORTS_USD: ['USD_KRW', 'WTI_FRED', 'KR_MANUFACTURING_PRODUCTION', 'KR_PPI_2020'],
  KR_MANUFACTURING_PRODUCTION: ['KR_EXPORTS_USD', 'KR_EQUIPMENT_INVESTMENT_INDEX', 'KR_CBSI', 'INDPRO'],
  KR_RETAIL_SALES_INDEX: ['KR_CCSI', 'KR_UNEMPLOYMENT_RATE', 'KR_CPI_2020', 'KR_POLICY_RATE', 'KR_IMPORTS_USD'],
  KR_EQUIPMENT_INVESTMENT_INDEX: ['KR_MANUFACTURING_PRODUCTION', 'KR_CBSI', 'KR_EXPORTS_USD', 'KR_REAL_GDP_QOQ'],
  KR_CCSI: ['KR_RETAIL_SALES_INDEX', 'KR_UNEMPLOYMENT_RATE', 'KR_CPI_2020', 'KR_POLICY_RATE'],
  KR_CBSI: ['KR_MANUFACTURING_PRODUCTION', 'KR_EQUIPMENT_INVESTMENT_INDEX', 'KR_EXPORTS_USD', 'KR_REAL_GDP_QOQ'],
  KR_PPI_2020: ['KR_CPI_2020', 'WTI_FRED', 'KR_IMPORTS_USD', 'KR_POLICY_RATE'],
  KR_UNEMPLOYMENT_RATE: ['KR_RETAIL_SALES_INDEX', 'KR_CCSI', 'KR_REAL_GDP_QOQ', 'KR_POLICY_RATE'],
};

export const RELATED_INDICATORS = Object.fromEntries(Object.entries(PREFERRED).map(([mainId, ids]) => [
  mainId, ids.map((id, index) => ({id, priority: index + 1, reason: CONTEXT[id][0], purpose: CONTEXT[id][1]})),
]));

export function recommendedIds(anchorId, catalog, overrides = {}, excluded = []) {
  const available = new Set(catalog.filter(item => !excluded.includes(item.id)).map(item => item.id));
  const preferred = RELATED_INDICATORS[anchorId]?.slice().sort((a, b) => a.priority - b.priority) || [];
  const used = new Set([anchorId]);
  return Array.from({length: 4}, (_, index) => {
    if (Object.prototype.hasOwnProperty.call(overrides, index) && overrides[index] === null) return null;
    const requested = overrides[index];
    const id = requested && available.has(requested) && !used.has(requested) ? requested
      : preferred.find(candidate => available.has(candidate.id) && !used.has(candidate.id))?.id;
    if (id) used.add(id);
    return id || null;
  });
}
