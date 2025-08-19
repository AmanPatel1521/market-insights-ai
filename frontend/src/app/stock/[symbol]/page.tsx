import StockDetailClientWrapper from './StockDetailClientWrapper';

export default async function StockDetailPage(props: {
  params: Promise<{ symbol: string }>
}) {
  const { symbol } = await props.params;

  return (
      <StockDetailClientWrapper symbol={symbol} />
  );
}