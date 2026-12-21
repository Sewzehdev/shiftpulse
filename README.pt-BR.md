# ShiftPulse

**Transforme exports da operação em um farol do turno**: atingimento da meta,
projeção de fechamento, unidades por hora (UPH), alertas e uma mensagem curta
pronta para colar no grupo.

[Read in English](README.md)

```
limpar  ->  juntar / unificar  ->  farol  ->  mensagem para o grupo
```

Centros de distribuição, fábricas e backoffices costumam tocar o turno em
planilhas: alguém baixa um export a cada hora, arruma as colunas, cola numa
pasta de trabalho e digita o status no WhatsApp ou no Teams. O ShiftPulse faz
esses passos pelo terminal, sem dependências além do Python (o suporte a Excel
é opcional).

> Situação: início (0.1). Os comandos abaixo funcionam e têm testes; a interface
> ainda pode mudar. Ideias e pull requests são bem-vindos, veja [Como contribuir](#como-contribuir).

## Instalação

```bash
pip install "shiftpulse[excel] @ git+https://github.com/Sewzehdev/shiftpulse"
```

Sem o `[excel]`, lê e grava só CSV.

## Começo rápido

Depois de instalar, grave os arquivos de exemplo (todos os dados são fictícios)
numa pasta nova e veja os comandos para testar:

```bash
shiftpulse demo teste-shiftpulse
```

Ou clone o repositório, que tem os mesmos arquivos em `examples/`:

```bash
git clone https://github.com/Sewzehdev/shiftpulse
cd shiftpulse
pip install -e ".[excel]"
shiftpulse scorecard examples/hourly_pt-BR.csv --lang pt-BR
```

```
Turno A · 09/03/2026 · fechado (8 de 8 h)

Área         Realizado    Meta  Ating.  Projeção  Proj. %    UPH  Farol
Recebimento      6.938   7.200   96,4%     6.938    96,4%   64,8  verde
Separação       10.978  11.200   98,0%    10.978    98,0%  115,6  verde
Embalagem        9.539   9.600   99,4%     9.539    99,4%   97,3  verde
Expedição        8.620   8.800   98,0%     8.620    98,0%   75,6  verde
TOTAL           36.075  36.800   98,0%    36.075    98,0%   87,1  verde
```

Com `--format message` sai só o texto para o grupo (aqui com o outro exemplo,
um turno ainda em andamento):

```bash
shiftpulse scorecard examples/hourly.csv --lang pt-BR --format message
```

```
*ShiftPulse · A · 03/03/2026*
Atualizado até 10h59 (5 de 8 h)

🟡 *Total:* 26.443 / 28.750 (92%)
Projeção de fechamento: 41.757 de 46.000 (91%)

🟢 Receiving: 4.989 / 5.000 (100%)
🟡 Putaway: 3.322 / 3.750 (89%)
🟢 Picking: 7.256 / 7.500 (97%)
🟡 Packing: 6.034 / 6.500 (93%)
🔴 Shipping: 4.842 / 6.000 (81%)

*Pontos de atenção*
• Shipping está em 80,7% da meta acumulada.
• Shipping deve fechar o turno com 80,9% da meta.
• Putaway está em 88,6% da meta acumulada.
• Putaway deve fechar o turno com 87,9% da meta.
```

## Comandos

### `scorecard`: o farol hora a hora de um turno

```bash
shiftpulse scorecard horas.xlsx --lang pt-BR                  # último turno com dados
shiftpulse scorecard horas.csv --date 2026-03-02 --shift C --lang pt-BR
shiftpulse scorecard horas.csv --lang pt-BR --format message
shiftpulse scorecard horas.csv --green 97 --yellow 90
shiftpulse scorecard horas.csv --shifts "Dia=07-19,Noite=19-07"
```

O arquivo tem **uma linha por área e por hora**. Os nomes de coluna são
reconhecidos em português e inglês, com ou sem acento: `data`, `hora` (ou
`faixa horária`), `setor` (ou `área`, `processo`, `etapa`), `realizado` (ou
`volume`, `qtd`), `meta` e, opcional, `pessoas` (ou `hc`, `headcount`) para o
UPH. Aceita `,`, `;` ou tabulação, datas `02/03/2026` ou `2026-03-02`, horas
`14`, `14:00` ou `14h` e números `1.234`, `1.234,5` ou `1,234.5`.

**Turnos** padrão: A 06–14, B 14–22, C 22–06. As horas depois da meia-noite
pertencem ao turno da noite do dia em que ele *começou*: 02h do dia 3 é o
turno C do dia 2.

**Cálculos**, por área:

- *Atingimento* = realizado / meta das horas com dado.
- *Meta do turno* = meta acumulada + meta média por hora × horas restantes.
- *Projeção* = realizado + média das 2 últimas horas × horas restantes.
- *UPH* = realizado / soma das pessoas em cada hora (pessoas-hora).
- *Farol*: verde a partir de 95%, amarelo a partir de 85%, vermelho abaixo.
- *Alertas*: área abaixo do verde; projeção abaixo do verde (só com o turno em
  andamento); última hora 15% ou mais abaixo da média das anteriores.

### `merge`: um arquivo só a partir de exports repetidos

```bash
shiftpulse merge exports/ -o rastreio.csv
shiftpulse merge "exports/*.csv" -o pedidos.xlsx --key pedido
```

Mantém uma linha por código (rastreio, pedido...) com os dados do export mais
recente, pela data no nome do arquivo (`AAAA-MM-DD_HH-MM-SS`) ou pela data do
arquivo. Aceita `.csv` e `.zip`.

Os exports são alinhados pelo nome da coluna, e o resultado tem a união de
todas as colunas, na ordem em que aparecem pela primeira vez. Uma coluna que
só existe em um export mais novo (por exemplo `delivery_attempts`) é mantida, e
as linhas de exports mais antigos que não a têm ficam com o valor vazio.

### `clean`: padronizar texto em CSV e Excel

```bash
shiftpulse clean dados/ --strip-accents --strip-symbols --upper
shiftpulse clean produtos.xlsx --columns "produto,cidade" --upper
```

Sempre tira espaços sobrando. Acentos, símbolos e maiúsculas são opcionais.
Células sem letras (números, datas) não mudam. No Excel, abas e formatação são
mantidas. O resultado vai para a pasta `cleaned/` ao lado de cada arquivo.

### `combine`: empilhar vários arquivos em um

```bash
shiftpulse combine "relatorios/*.xlsx" -o tudo.xlsx
```

As colunas são casadas pelo nome e a coluna `source_file` diz de qual arquivo
veio cada linha.

## Como contribuir

Toda contribuição é bem-vinda, inclusive documentação, exemplos e traduções.
Comece pelo [CONTRIBUTING.md](CONTRIBUTING.md) e pelas issues com o rótulo
[`good first issue`](https://github.com/Sewzehdev/shiftpulse/labels/good%20first%20issue).
Issues e pull requests podem ser escritos em português ou inglês.

## Origem

O ShiftPulse começou como pequenas demonstrações de navegador e agora é um
pacote Python aberto a colaboração. Todos os dados de exemplo são fictícios.

Feito por [Sewzeh](https://sewzehdev.github.io) (Aline Rocha) · [Licença MIT](LICENSE)
