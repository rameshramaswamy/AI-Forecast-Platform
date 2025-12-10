resource "aws_db_instance" "timescale" {
  identifier           = "niora-timescale-db"
  engine               = "postgres"
  engine_version       = "14.7"
  instance_class       = "db.t3.medium"
  allocated_storage    = 20
  db_name              = var.db_name
  username             = var.db_user
  password             = var.db_password
  publicly_accessible  = false
  skip_final_snapshot  = true

  tags = {
    Environment = var.environment
    Project     = "Niora Horizon"
  }
}