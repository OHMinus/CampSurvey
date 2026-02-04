import json

# 値を.env用に安全に加工する関数
def format_env_value(val):
    """
    値を.envファイルに書き込むために安全な形式にフォーマットします。
    辞書やリストはJSON文字列に変換し、文字列内のダブルクォートはエスケープします。

    Args:
        val: フォーマットする値（文字列、辞書、リストなど）。

    Returns:
        str: .env形式に適した文字列（ダブルクォートで囲まれる）。
    """
    # 値が辞書やリストの場合は、JSON文字列に変換
    if isinstance(val, (dict, list)):
        val = json.dumps(val)
    
    # すでに文字列の場合も、改行やクォートが含まれる可能性があるため
    # 基本的にはダブルクォートで囲み、中のダブルクォートをエスケープする
    safe_val = str(val).replace('"', '\\"')
    return f'"{safe_val}"'

def create_env_file(data, output_path=".env"):
    """
    Azure DevOpsなどからエクスポートされたJSONデータ（name/valueペアのリスト）を読み込み、
    .envファイルを作成します。

    Args:
        data (list): 環境変数データのリスト（[{'name': 'KEY', 'value': 'VAL'}, ...]）。
        output_path (str): 出力する.envファイルのパス。
    """
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            for item in data:
                key = item.get("name")
                value = item.get("value")
                
                if key:
                    # 値を安全な形式に変換して書き込み
                    safe_value = format_env_value(value)
                    f.write(f"{key}={safe_value}\n")
        print(f"成功: {output_path} を作成しました。")
    except Exception as e:
        print(f"エラー: .env ファイルの作成中に問題が発生しました。詳細: {e}")

if __name__ == "__main__":
    print("Azure DevOps からエクスポートした JSON ファイルを .env ファイルに変換します。")
    input_path = input("変換する JSON ファイルのパスを入力してください: ")
    output_path = input("出力する .env ファイルのパスを入力してください（デフォルト: .env）: ") or ".env"
    
    try:
        with open(input_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        create_env_file(data, output_path)
    except FileNotFoundError:
        print(f"エラー: ファイル {input_path} が見つかりません。")
    except json.JSONDecodeError:
        print(f"エラー: ファイル {input_path} は有効な JSON 形式ではありません。")  