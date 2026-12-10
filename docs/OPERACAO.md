# Operação de RH e administração

## Perfis

- Funcionário: visualiza e altera somente os próprios dados permitidos.
- RH: consulta funcionários, solicitações, folgas, relatórios e auditoria permitidos.
- Administrador: gerencia contas, perfis, ativações e configurações administrativas.

## Solicitações de ajuste

O funcionário cria pedidos de correção ou inclusão com justificativa. O pedido não altera marcações até uma decisão de RH/admin. O RH ou administrador registra uma observação ao aprovar ou rejeitar.

Não permita que o usuário solicitante decida o próprio pedido.

## Auditoria

RH/admin podem consultar auditoria por período e exportar até 5.000 eventos por consulta. Defina uma política interna de retenção e mantenha logs de backup e restauração fora do banco sempre que possível.

## Senhas e PIN

- Senhas são armazenadas com bcrypt.
- PIN rápido é somente para terminal interno controlado.
- PIN expira como autorização rápida após dois minutos.
- Cinco tentativas inválidas bloqueiam o PIN por 15 minutos.
- O PIN não concede acesso às páginas internas.

## Localização

Cada área ativa exige nome, coordenadas geográficas e raio em metros. Cadastre áreas em **Administração** com o raio inicial recomendado de 300 metros.

Quando a localização não estiver disponível:

- mantenha o navegador aberto em HTTPS;
- confirme a permissão de localização;
- desative serviços de VPN ou GPS falso;
- aguarde uma precisão menor que 100 metros;
- use o registro fora da área somente por justificativa administrativa, conforme a política interna.

## Operação mensal

No início de cada mês:

1. confirme o workflow mensal no GitHub Actions;
2. revise pendências antes da execução seguinte;
3. não apague marcações existentes;
4. valide o arquivo ZIP e a entrega aos endereços corretos;
5. investigue falhas sem alterar o banco manualmente.
