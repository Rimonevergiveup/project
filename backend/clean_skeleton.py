import os

def clean_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    modified = False
    new_lines = []
    for line in lines:
        if 'Josephson' in line and 'placeholder' in line:
            modified = True
            continue
        new_lines.append(line)
        
    if modified:
        print(f"Cleaning: {filepath}")
        # Strip trailing newlines or whitespaces to clean up
        content = "".join(new_lines).rstrip() + "\n"
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)

def main():
    app_dir = 'app'
    for root, dirs, files in os.walk(app_dir):
        for file in files:
            if file.endswith('.py'):
                clean_file(os.path.join(root, file))

if __name__ == '__main__':
    main()
