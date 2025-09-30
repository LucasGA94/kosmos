#!/bin/bash

# Check if inside a git repository, initialize if not
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "Not inside a Git repository. Initializing a new one..."
    git init
    echo "Git repository initialized."
fi

# Check if remote repository is configured
if ! git remote | grep origin >/dev/null; then
    echo "No remote repository configured."
    read -p "Enter the remote repository URL (e.g., https://github.com/user/repo.git): " remote_url
    if [ -z "$remote_url" ]; then
        echo "Error: No URL provided. Exiting."
        exit 1
    fi
    git remote add origin "$remote_url"
    echo "Remote 'origin' added with URL: $remote_url"
fi

# Check if there are any changes to commit
if [ -z "$(git status --porcelain)" ]; then
    echo "No changes to commit."
    exit 0
fi

# Run git status
echo "Running git status..."
git status

# Prompt for commit message
read -p "Enter commit message: " commit_message
if [ -z "$commit_message" ]; then
    echo "Error: Commit message cannot be empty. Exiting."
    exit 1
fi

# Add all changes
echo "Running git add . ..."
git add .

# Commit changes
echo "Committing changes..."
git commit -m "$commit_message"

# Check if main branch exists, if not, assume master or create main
if git show-ref --verify --quiet refs/heads/main; then
    branch="main"
elif git show-ref --verify --quiet refs/heads/master; then
    branch="master"
else
    # No main or master branch exists, set up main
    branch="main"
    git branch -M main
fi

# Check if the branch has an upstream set
if ! git rev-parse --abbrev-ref --symbolic-full-name @{u} >/dev/null 2>&1; then
    echo "Setting upstream for branch '$branch' to origin/$branch..."
    git push --set-upstream origin "$branch"
else
    # Push changes
    echo "Pushing to origin $branch..."
    git push origin "$branch"
fi

echo "Push completed successfully!"
