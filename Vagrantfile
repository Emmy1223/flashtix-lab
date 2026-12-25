Vagrant.configure("2") do |config|
  config.vm.box = "ubuntu/jammy64"
  config.vm.boot_timeout = 600
  config.vm.synced_folder ".", "/vagrant", SharedFoldersEnableSymlinksCreate: false

  config.vm.provider "virtualbox" do |vb|
    vb.customize ["modifyvm", :id, "--uart1", "off"]
  end

  # Web Tier VM
  config.vm.define "web-vm" do |web|
    web.vm.hostname = "web-vm"
    web.vm.network "private_network", ip: "192.168.56.10"
    web.vm.network "forwarded_port", guest: 22, host: 2222, id: "ssh", auto_correct: true
    web.vm.provider "virtualbox" do |vb|
      vb.memory = 1024
      vb.cpus = 2
    end
  end

  # Database Tier VM
  config.vm.define "db-vm" do |db|
    db.vm.hostname = "db-vm"
    db.vm.network "private_network", ip: "192.168.56.11"
    db.vm.network "forwarded_port", guest: 22, host: 2200, id: "ssh", auto_correct: true
    db.vm.provider "virtualbox" do |vb|
      vb.memory = 1024
      vb.cpus = 1
    end
  end

  # Redis + Sentinel VM 1
  config.vm.define "redis-1" do |r1|
    r1.vm.hostname = "redis-1"
    r1.vm.network "private_network", ip: "192.168.56.12"
    r1.vm.network "forwarded_port", guest: 22, host: 2201, id: "ssh", auto_correct: true
    r1.vm.provider "virtualbox" do |vb|
      vb.memory = 512
      vb.cpus = 1
    end
  end

  # Redis + Sentinel VM 2
  config.vm.define "redis-2" do |r2|
    r2.vm.hostname = "redis-2"
    r2.vm.network "private_network", ip: "192.168.56.13"
    r2.vm.network "forwarded_port", guest: 22, host: 2202, id: "ssh", auto_correct: true
    r2.vm.provider "virtualbox" do |vb|
      vb.memory = 512
      vb.cpus = 1
    end
  end
end