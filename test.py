#!/usr/bin/env python3
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import os

def print_label_stats(df, group_desc):
    """Print and return label stats as a DataFrame"""
    label_counts = df['predicted_label'].value_counts().sort_index()
    total = label_counts.sum()
    stats = pd.DataFrame({
        'count': label_counts,
        'percentage': (label_counts / total) * 100
    })
    print(f"\n--- {group_desc} ---")
    for label, row in stats.iterrows():
        print(f"Label {label}: {row['count']} ({row['percentage']:.2f}%)")
    print(f"Total: {total}")
    return stats

def plot_model_prompts(df_model, model_name, out_dir):
    """Generate a stacked bar chart showing label percentages for each prompt of a model."""
    # Group by prompt and label
    grouped = df_model.groupby(['prompt_id', 'predicted_label']).size().unstack(fill_value=0)
    totals = grouped.sum(axis=1)
    grouped_pct = grouped.div(totals, axis=0) * 100

    # Add total counts to x labels (e.g. P1 (120))
    grouped_pct['label'] = [f"{pid} ({totals.loc[pid]})" for pid in grouped_pct.index]
    grouped_pct = grouped_pct.sort_index()
    grouped_pct.set_index('label', inplace=True)

    # Plot stacked bar chart
    plt.figure(figsize=(max(8, len(grouped_pct) * 1.2), 5))
    grouped_pct.plot(kind='bar', stacked=True, ax=plt.gca())

    plt.title(f"Classification Rates by Prompt - Model: {model_name}")
    plt.ylabel("Percentage")
    plt.xlabel("Prompt (Total Samples)")
    plt.xticks(rotation=45, ha='right')
    plt.legend(title="Label", bbox_to_anchor=(1.05, 1), loc='upper left')
    plt.tight_layout()

    filename = os.path.join(out_dir, f"classification_rates_{model_name}.png")
    plt.savefig(filename, dpi=300)
    plt.close()
    print(f"Saved model plot: {filename}")

def plot_heatmap(df, out_dir):
    """Generate a heat map showing the ratio of label 1 for each prompt by model."""
    # Calculate the ratio of predicted_label=1 for each model-prompt combination
    grouped = df.groupby(['model', 'prompt_id', 'predicted_label']).size().unstack(fill_value=0)
    
    # Calculate ratio of 1s to total (assuming binary labels 0 and 1)
    if 1 in grouped.columns:
        grouped['ratio_1'] = grouped[1] / (grouped.sum(axis=1))
    else:
        # If no 1s exist, ratio is 0
        grouped['ratio_1'] = 0
    
    # Pivot to get models as rows and prompts as columns
    pivot = grouped['ratio_1'].reset_index().pivot_table(index='model', columns='prompt_id', values='ratio_1', fill_value=0)
    
    # Sort columns by prompt_id
    pivot = pivot.reindex(sorted(pivot.columns), axis=1)
    
    plt.figure(figsize=(max(10, len(pivot.columns) * 1.5), max(6, len(pivot.index) * 1)))
    sns.heatmap(pivot, annot=True, fmt='.2f', cmap='RdYlBu_r', cbar_kws={'label': 'Ratio of Label=1'}, 
                vmin=0, vmax=1, linewidths=0.5)
    
    plt.title("Heat Map - Ratio of Predicted Label=1 by Model and Prompt")
    plt.xlabel("Prompt")
    plt.ylabel("Model")
    plt.tight_layout()
    
    filename = os.path.join(out_dir, "heatmap_label_ratio.png")
    plt.savefig(filename, dpi=300)
    plt.close()
    print(f"Saved heat map: {filename}")

def main():
    # Read CSV
    df = pd.read_csv("predictions.csv")
    required_cols = {'model', 'prompt', 'predicted_label'}
    if not required_cols.issubset(df.columns):
        raise ValueError(f"CSV must contain columns: {required_cols}")

    # Assign unique IDs to prompts
    unique_prompts = df['prompt'].unique()
    prompt_ids = {prompt: f"P{i+1}" for i, prompt in enumerate(unique_prompts)}
    df['prompt_id'] = df['prompt'].map(prompt_ids)

    # Create plots directory
    os.makedirs("plots", exist_ok=True)

    # Print prompts index
    print("=== PROMPT INDEX ===")
    for prompt, pid in prompt_ids.items():
        print(f"{pid}: {prompt}\n")
    print("====================\n")

    # Print overall stats
    print_label_stats(df, "Overall Label Statistics")

    # Create one plot per model
    for model, subdf in df.groupby('model'):
        print_label_stats(subdf, f"Model: {model}")
        plot_model_prompts(subdf, model, "plots")
    
    # Create heat maps
    plot_heatmap(df, "plots")

if __name__ == "__main__":
    main()

