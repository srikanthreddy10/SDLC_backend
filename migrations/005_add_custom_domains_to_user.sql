-- Add custom_domains column to user table
ALTER TABLE "user" ADD COLUMN custom_domains JSON DEFAULT '[]' NOT NULL;
