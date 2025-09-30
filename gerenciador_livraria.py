import sqlite3
import csv
import os
import shutil
import logging
from datetime import datetime
from pathlib import Path


try:
    from tabulate import tabulate
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
except ImportError:
    print("="*60)
    print("BIBLIOTECAS NECESSÁRIAS NÃO ENCONTRADAS")
    print("Por favor, instale 'tabulate' e 'reportlab' para usar todas as funcionalidades.")
    print("Execute no seu terminal: pip install tabulate reportlab")
    print("="*60)
    exit() 

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
BACKUPS_DIR = BASE_DIR / "backups"
EXPORTS_DIR = BASE_DIR / "exports"
LOGS_DIR = BASE_DIR / "logs"
DB_FILE = DATA_DIR / "livraria.db"
CSV_EXPORT_FILE = EXPORTS_DIR / "livros_exportados.csv"
HTML_EXPORT_FILE = EXPORTS_DIR / "relatorio_livros.html"
PDF_EXPORT_FILE = EXPORTS_DIR / "relatorio_livros.pdf"
LOG_FILE = LOGS_DIR / "livraria.log"

def configurar_ambiente():
    """Cria os diretórios necessários se não existirem."""
    DATA_DIR.mkdir(exist_ok=True)
    BACKUPS_DIR.mkdir(exist_ok=True)
    EXPORTS_DIR.mkdir(exist_ok=True)
    LOGS_DIR.mkdir(exist_ok=True)

def configurar_logging():
    """Configura o sistema de logging para registrar eventos em um arquivo."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(LOG_FILE, encoding='utf-8'),
            logging.StreamHandler() #
        ]
    )

def conectar_bd():
    """Conecta ao banco de dados SQLite e cria a tabela se necessário."""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS livros (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            autor TEXT NOT NULL,
            ano_publicacao INTEGER,
            preco REAL,
            UNIQUE(titulo, autor, ano_publicacao)
        );
        """)
        conn.commit()
        logging.info("Conexão com o banco de dados estabelecida com sucesso.")
        return conn
    except sqlite3.Error as e:
        logging.error(f"Erro ao conectar ao banco de dados: {e}")
        return None

def limpar_backups_antigos(manter=5):
    """Remove backups antigos, mantendo apenas os 5 mais recentes."""
    try:
        backups = [f for f in BACKUPS_DIR.iterdir() if f.is_file() and f.name.startswith('backup_livraria_')]
        backups.sort(key=os.path.getmtime)
        if len(backups) > manter:
            for backup_a_remover in backups[:-manter]:
                backup_a_remover.unlink()
                logging.info(f"Backup antigo removido: {backup_a_remover.name}")
    except Exception as e:
        logging.error(f"Erro ao limpar backups antigos: {e}")

def fazer_backup(manual=False):
    """Cria uma cópia de segurança do banco de dados com timestamp."""
    if not DB_FILE.exists():
        logging.warning("Nenhum banco de dados encontrado para backup.")
        return
    limpar_backups_antigos()
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    backup_path = BACKUPS_DIR / f"backup_livraria_{timestamp}.db"
    try:
        shutil.copy2(DB_FILE, backup_path)
        msg = f"Backup {'manual' if manual else 'automático'} realizado: {backup_path.name}"
        logging.info(msg)
        if manual:
            print(f"{msg}")
    except Exception as e:
        logging.error(f"Falha ao criar backup: {e}")

def _obter_todos_livros(conn):
    """Função interna para buscar todos os livros do banco de dados."""
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id, titulo, autor, ano_publicacao, preco FROM livros ORDER BY titulo;")
        return cursor.fetchall()
    except sqlite3.Error as e:
        logging.error(f"Erro ao buscar livros: {e}")
        return []

def adicionar_livro(conn):
    print("\n--- Adicionar Novo Livro ---")
    titulo = input("Digite o título do livro: ").strip()
    autor = input("Digite o autor do livro: ").strip()

    if not titulo or not autor:
        print("Título e Autor não podem ser vazios.")
        return

    while True:
        try:
            ano = int(input("Digite o ano de publicação: "))
            ano_atual = datetime.now().year
            if 1 <= ano <= ano_atual: break
            print(f"Ano inválido. Digite um valor entre 1 e {ano_atual}.")
        except ValueError:
            print("Ano inválido. Por favor, insira um número inteiro.")

    while True:
        try:
            preco = float(input("Digite o preço do livro (ex: 49,90): ").replace(',', '.'))
            if preco >= 0: break
            print("Preço não pode ser negativo.")
        except ValueError:
            print("Preço inválido. Por favor, insira um número.")
            
    try:
        fazer_backup()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO livros (titulo, autor, ano_publicacao, preco)
            VALUES (?, ?, ?, ?)
        """, (titulo, autor, ano, preco))
        conn.commit()
        logging.info(f"Livro adicionado: '{titulo}' por {autor}")
        print(f"Livro '{titulo}' adicionado com sucesso!")
    except sqlite3.IntegrityError:
        logging.warning(f"Tentativa de adicionar livro duplicado: '{titulo}', {autor}, {ano}")
        print("Esse livro (título, autor e ano) já está cadastrado!")
    except sqlite3.Error as e:
        logging.error(f"Erro ao adicionar livro: {e}")

def exibir_livros(conn):
    livros = _obter_todos_livros(conn)
    if not livros:
        print("\nNenhum livro cadastrado.")
    else:
        headers = ["ID", "Título", "Autor", "Ano", "Preço (R$)"]
        tabela = [[livro[0], livro[1], livro[2], livro[3], f"{livro[4]:.2f}".replace('.',',')] for livro in livros]
        print("\n" + tabulate(tabela, headers=headers, tablefmt="fancy_grid"))

def atualizar_preco(conn):
    exibir_livros(conn)
    livros = _obter_todos_livros(conn)
    if not livros: return

    try:
        livro_id = int(input("Digite o ID do livro que deseja atualizar: "))
        novo_preco = float(input("Digite o novo preço: ").replace(',', '.'))
        if novo_preco < 0:
            print("Preço inválido.")
            return
    except ValueError:
        print("Entrada inválida. ID deve ser um número inteiro e preço um número.")
        return

    try:
        fazer_backup()
        cursor = conn.cursor()
        cursor.execute("UPDATE livros SET preco = ? WHERE id = ?;", (novo_preco, livro_id))
        if cursor.rowcount == 0:
            print("Nenhum livro encontrado com esse ID.")
        else:
            conn.commit()
            logging.info(f"Preço do livro ID {livro_id} atualizado para {novo_preco:.2f}.")
            print("Preço atualizado com sucesso!")
    except sqlite3.Error as e:
        logging.error(f"Erro ao atualizar preço do livro ID {livro_id}: {e}")

def remover_livro(conn):
    exibir_livros(conn)
    livros = _obter_todos_livros(conn)
    if not livros: return

    try:
        livro_id = int(input("Digite o ID do livro que deseja remover: "))
    except ValueError:
        print("ID inválido.")
        return

    confirmacao = input(f"Tem certeza que deseja remover o livro com ID {livro_id}? (s/n): ").lower()
    if confirmacao != 's':
        print("Operação cancelada.")
        return

    try:
        fazer_backup()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM livros WHERE id = ?;", (livro_id,))
        if cursor.rowcount == 0:
            print("Nenhum livro encontrado com esse ID.")
        else:
            conn.commit()
            logging.info(f"Livro com ID {livro_id} removido.")
            print("Livro removido com sucesso!")
    except sqlite3.Error as e:
        logging.error(f"Erro ao remover livro com ID {livro_id}: {e}")

def buscar_por_autor(conn):
    autor_busca = input("\nDigite o nome do autor (ou parte): ").strip()
    if not autor_busca: return
    
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM livros WHERE autor LIKE ? ORDER BY titulo;", (f'%{autor_busca}%',))
    livros = cursor.fetchall()

    if not livros:
        print("Nenhum livro encontrado para este autor.")
    else:
        headers = ["ID", "Título", "Autor", "Ano", "Preço (R$)"]
        tabela = [[livro[0], livro[1], livro[2], livro[3], f"{livro[4]:.2f}".replace('.',',')] for livro in livros]
        print("\n" + tabulate(tabela, headers=headers, tablefmt="fancy_grid"))

def exportar_para_csv(conn):
    livros = _obter_todos_livros(conn)
    if not livros:
        print("Não há dados para exportar.")
        return
    try:
        with open(CSV_EXPORT_FILE, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['id', 'titulo', 'autor', 'ano_publicacao', 'preco'])
            writer.writerows(livros)
        logging.info(f"{len(livros)} registros exportados para CSV.")
        print(f"{len(livros)} registros exportados para {CSV_EXPORT_FILE}")
    except IOError as e:
        logging.error(f"Erro ao exportar CSV: {e}")

def importar_de_csv(conn):
    caminho_csv = input("Digite o caminho do arquivo CSV: ").strip()
    
    try:
        if not Path(caminho_csv).is_file():
            raise FileNotFoundError
        
        cursor = conn.cursor()
        cursor.execute("SELECT titulo, autor, ano_publicacao FROM livros")
        livros_existentes = {tuple(row) for row in cursor.fetchall()}
        
        livros_para_inserir = []
        total, ignorados, duplicados = 0, 0, 0

        with open(caminho_csv, 'r', newline='', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for linha in reader:
                total += 1
                try:
                    titulo = linha.get('titulo', '').strip()
                    autor = linha.get('autor', '').strip()
                    ano = int(linha.get('ano_publicacao', ''))
                    preco = float(linha.get('preco', '').replace(',', '.'))

                    if not titulo or not autor:
                        ignorados += 1
                        continue
                    
                    if (titulo, autor, ano) in livros_existentes:
                        duplicados += 1
                        continue

                    livros_para_inserir.append((titulo, autor, ano, preco))
                    livros_existentes.add((titulo, autor, ano))
                
                except (ValueError, TypeError) as e:
                    logging.warning(f"Linha ignorada no CSV por erro de parsing: {linha}. Erro: {e}")
                    ignorados += 1
                    continue
        
        if livros_para_inserir:
            fazer_backup()
            cursor.executemany("INSERT INTO livros (titulo, autor, ano_publicacao, preco) VALUES (?, ?, ?, ?);", livros_para_inserir)
            conn.commit()
        
        resumo = f"Importação concluída. Inseridos: {len(livros_para_inserir)}, Duplicados: {duplicados}, Inválidos: {ignorados}, Total: {total}."
        logging.info(resumo)
        print("\n--- Resumo da Importação ---")
        print(f"Total de linhas processadas: {total}")
        print(f"Livros inseridos: {len(livros_para_inserir)}")
        print(f"Livros duplicados (ignorados): {duplicados}")
        print(f"Linhas com dados inválidos (ignoradas): {ignorados}")
    
    except FileNotFoundError:
        logging.error(f"Arquivo CSV não encontrado em: {caminho_csv}")
        print("Arquivo não encontrado.")
    except Exception as e:
        logging.error(f"Erro crítico ao importar CSV: {e}")

def _gerar_rodape_pdf(canvas, doc):
    """Função auxiliar para desenhar o rodapé no PDF."""
    canvas.saveState()
    canvas.setFont('Helvetica', 9)
    data_geracao = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    texto_rodape = f"Relatório gerado em: {data_geracao} | Total de livros: {doc.total_livros}"
    canvas.drawString(A4[0]/2 - 100, 20, texto_rodape)
    canvas.restoreState()

def gerar_relatorio_html(conn):
    livros = _obter_todos_livros(conn)
    if not livros:
        print("Não há dados para gerar relatório.")
        return
    try:
        with open(HTML_EXPORT_FILE, 'w', encoding='utf-8') as f:
            data_geracao = datetime.now().strftime("%d/%m/%Y às %H:%M:%S")
            html = f"""
            <!DOCTYPE html><html lang="pt-BR"><head><meta charset="UTF-8"><title>Relatório de Livros</title>
            <style>
                body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 20px; background-color: #f4f4f9; }}
                .container {{ max-width: 1000px; margin: auto; background: white; padding: 20px; box-shadow: 0 0 10px rgba(0,0,0,0.1); }}
                h1 {{ color: #333; }}
                p {{ color: #666; }}
                table {{ border-collapse: collapse; width: 100%; margin-top: 20px; }}
                th, td {{ border: 1px solid #ddd; text-align: left; padding: 12px; }}
                tr:nth-child(even) {{ background-color: #f9f9f9; }}
                tr:hover {{ background-color: #f1f1f1; }}
                th {{ background-color: #007bff; color: white; text-transform: uppercase; letter-spacing: 1px; }}
            </style>
            </head><body><div class="container">
                <h1>Relatório de Livros</h1>
                <p>Gerado em: {data_geracao} | Total de livros: {len(livros)}</p>
                <table><tr><th>ID</th><th>Título</th><th>Autor</th><th>Ano</th><th>Preço (R$)</th></tr>
            """
            for livro in livros:
                html += f"<tr><td>{livro[0]}</td><td>{livro[1]}</td><td>{livro[2]}</td><td>{livro[3]}</td><td>{livro[4]:.2f}</td></tr>"
            html += "</table></div></body></html>"
            f.write(html)
        logging.info(f"Relatório HTML gerado com {len(livros)} livros.")
        print(f"Relatório HTML gerado em {HTML_EXPORT_FILE}")
    except IOError as e:
        logging.error(f"Erro ao gerar relatório HTML: {e}")

def gerar_relatorio_pdf(conn):
    livros = _obter_todos_livros(conn)
    if not livros:
        print("Não há dados para gerar relatório.")
        return
    try:
        doc = SimpleDocTemplate(str(PDF_EXPORT_FILE), pagesize=landscape(A4))
        doc.total_livros = len(livros)
        
        styles = getSampleStyleSheet()
        elements = [Paragraph("Relatório de Livros da Livraria", styles['Title']), Spacer(1, 24)]

        data = [["ID", "Título", "Autor", "Ano", "Preço (R$)"]] + \
               [[livro[0], livro[1], livro[2], livro[3], f"{livro[4]:.2f}"] for livro in livros]

        table = Table(data, colWidths=[40, 300, 200, 60, 80])
        style = TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ])
        table.setStyle(style)
        
        elements.append(table)
        doc.build(elements, onFirstPage=_gerar_rodape_pdf, onLaterPages=_gerar_rodape_pdf)
        logging.info(f"Relatório PDF gerado com {len(livros)} livros.")
        print(f"Relatório PDF gerado em {PDF_EXPORT_FILE}")
    except Exception as e:
        logging.error(f"Erro ao gerar relatório PDF: {e}")

def mostrar_menu():
    print("\n" + "="*15 + " Sistema de Gerenciamento de Livraria " + "="*15)
    menu = {
        "1": "Adicionar novo livro", "2": "Exibir todos os livros",
        "3": "Atualizar preço", "4": "Remover um livro",
        "5": "Buscar por autor", "6": "Exportar para CSV",
        "7": "Importar de CSV", "8": "Fazer backup manual",
        "9": "Gerar relatório HTML", "10": "Gerar relatório PDF",
        "11": "Sair"
    }
    for key, value in menu.items():
        print(f"{key}. {value}")
    print("=" * 61)

def main():
    configurar_ambiente()
    configurar_logging()
    conn = conectar_bd()
    if not conn: return

    while True:
        mostrar_menu()
        escolha = input("Escolha uma opção: ")
        if escolha == '1': adicionar_livro(conn)
        elif escolha == '2': exibir_livros(conn)
        elif escolha == '3': atualizar_preco(conn)
        elif escolha == '4': remover_livro(conn)
        elif escolha == '5': buscar_por_autor(conn)
        elif escolha == '6': exportar_para_csv(conn)
        elif escolha == '7': importar_de_csv(conn)
        elif escolha == '8': fazer_backup(manual=True)
        elif escolha == '9': gerar_relatorio_html(conn)
        elif escolha == '10': gerar_relatorio_pdf(conn)
        elif escolha == '11':
            print("Saindo... Até logo!")
            logging.info("Sistema encerrado pelo usuário.")
            break
        else:
            print("Opção inválida. Tente novamente.")
    conn.close()

if __name__ == "__main__":
    main()